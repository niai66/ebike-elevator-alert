from dataclasses import asdict
import logging
from threading import Event
import time

import cv2
from sqlalchemy.orm import Session, sessionmaker

from app.ai.detector import YoloDetector
from app.ai.pipeline import DetectionPipeline
from app.ai.roi import RoiRegion
from app.ai.tracking import ByteTrackConfig, ClassAwareByteTrackAdapter
from app.ai.violation import (
    EventAction,
    ViolationRuleConfig,
    ViolationState,
    ViolationStateMachine,
)
from app.ai.visualizer import DetectionVisualizer
from app.models.detection_task import DetectionTask
from app.models.video_source import VideoSource
from app.realtime.events import WebSocketEventBus
from app.realtime.frames import FrameRegistry
from app.services.alarm_lifecycle_service import AlarmLifecycleService
from app.services.delivery_outbox_service import list_pending, mark_sent
from app.services.entry_event_service import EntryEventService
from app.services.file_storage import FileStorageService
from app.services.source_context import SourceSnapshot, resolve_source_snapshot
from app.utils.time import utc_now
from app.video.base import VideoSourceError
from app.video.file_source import FileVideoSource
from app.video.rtsp_source import RTSPSource
from app.worker.config import WorkerRuntimeConfig


logger = logging.getLogger(__name__)


class DetectionWorkerError(RuntimeError):
    """Raised when a detection task cannot complete."""


class DetectionWorker:
    def __init__(
        self,
        *,
        task_id: int,
        config: WorkerRuntimeConfig,
        detector: YoloDetector,
        stop_event: Event,
        session_factory: sessionmaker[Session],
        storage: FileStorageService,
        event_bus: WebSocketEventBus,
        frame_registry: FrameRegistry,
    ) -> None:
        self.task_id = task_id
        self.config = config
        self.detector = detector
        self.stop_event = stop_event
        self.session_factory = session_factory
        self.storage = storage
        self.event_bus = event_bus
        self.frame_registry = frame_registry
        self.alarm_service = AlarmLifecycleService(storage)
        self.entry_event_service = EntryEventService()
        self._frame_buffer = frame_registry.get_or_create(task_id)

    def run(self) -> None:
        db = self.session_factory()
        task: DetectionTask | None = None
        try:
            task, source, source_snapshot = self._load_task_and_source(db)
            self._mark_running(db, task)
            self._publish_status("running", progress=0)

            if self.stop_event.is_set():
                self._finish(db, task, status="stopped", progress=0)
                self._publish_status("stopped", progress=0)
                return

            self._execute_detection(db, task, source, source_snapshot)
        except Exception as exc:
            db.rollback()
            message = str(exc) or exc.__class__.__name__
            logger.exception("检测任务失败: task_id=%s", self.task_id)
            if task is not None:
                try:
                    self._finish(
                        db,
                        task,
                        status="failed",
                        progress=task.progress,
                        error_message=message[:500],
                    )
                except Exception:
                    db.rollback()
            self.event_bus.publish(
                self.task_id,
                self._message(
                    "error",
                    {
                        "message": message[:500],
                    },
                ),
            )
            self._publish_status(
                "failed",
                progress=task.progress if task is not None else 0,
                error_message=message[:500],
            )
        finally:
            self._frame_buffer.close()
            db.close()

    def _load_task_and_source(
        self,
        db: Session,
    ) -> tuple[DetectionTask, VideoSource, SourceSnapshot]:
        task = db.get(DetectionTask, self.task_id)
        if task is None:
            raise DetectionWorkerError("检测任务不存在")
        source = db.get(VideoSource, task.source_id)
        if source is None:
            raise DetectionWorkerError("视频源不存在")
        if source.source_type == "file" and source.storage_path:
            return task, source, resolve_source_snapshot(db, source)
        if source.source_type == "rtsp" and source.source_uri:
            return task, source, resolve_source_snapshot(db, source)
        raise DetectionWorkerError("不支持的视频源配置")

    def _mark_running(self, db: Session, task: DetectionTask) -> None:
        task.status = "running"
        task.start_time = utc_now()
        task.end_time = None
        task.error_message = None
        task.progress = 0
        task.processed_frames = 0
        db.commit()
        db.refresh(task)

    def _execute_detection(
        self,
        db: Session,
        task: DetectionTask,
        source: VideoSource,
        source_snapshot: SourceSnapshot,
    ) -> None:
        if not source.roi_config:
            raise DetectionWorkerError("视频源尚未配置 ROI")
        roi = RoiRegion.from_dict(source.roi_config)
        is_live = source.source_type == "rtsp"
        if is_live:
            video_source = RTSPSource(
                source.source_uri or "",
                stop_event=self.stop_event,
            )
        else:
            video_path = self.storage.resolve_video_path(source.storage_path or "")
            video_source = FileVideoSource(video_path)
        target_classes = frozenset(self.config.target_classes)
        tracker = ClassAwareByteTrackAdapter(
            ByteTrackConfig(
                track_high_threshold=self.config.track_high_threshold,
                track_low_threshold=self.config.track_low_threshold,
                new_track_threshold=self.config.track_new_threshold,
                track_buffer=self.config.track_buffer,
                match_threshold=self.config.track_match_threshold,
            )
        )
        state_machine = ViolationStateMachine(
            event_namespace=f"task:{task.id}:{source.id}",
            roi=roi,
            config=ViolationRuleConfig(
                candidate_class_names=target_classes,
                entry_frames=self.config.entry_frames,
                exit_frames=self.config.exit_frames,
                lost_grace_frames=self.config.lost_grace_frames,
                alarm_cooldown_ms=self.config.alarm_cooldown_seconds * 1000,
                min_alarm_confidence=self.config.alarm_confidence_threshold,
                detect_initial_inside=self.config.detect_initial_inside,
                effective_frames=self.config.effective_frames,
            ),
        )
        pipeline = DetectionPipeline(
            detector=self.detector,
            tracker=tracker,
            roi=roi,
            state_machine=state_machine,
            confidence=self.config.confidence,
            iou=self.config.iou,
            image_size=self.config.image_size,
            allowed_class_names=set(target_classes) | {"person"},
        )
        visualizer = DetectionVisualizer()

        processed_frames = 0
        source_frames = 0
        stopped = False
        last_frame_index = -1
        last_video_time_ms = 0.0
        last_websocket_publish = 0.0
        last_commit = time.monotonic()
        expected_processed: int | None = None

        try:
            with video_source as video:
                metadata = video.metadata
                task.total_frames = None if is_live else metadata.total_frames
                if is_live:
                    source.status = "online"
                    source.last_seen_time = utc_now()
                db.commit()
                if not is_live:
                    expected_processed = max(
                        1,
                        (
                            metadata.total_frames
                            + self.config.frame_interval
                            - 1
                        )
                        // self.config.frame_interval,
                    )

                while True:
                    if self.stop_event.is_set():
                        stopped = True
                        break

                    packet = video.read()
                    if packet is None:
                        if is_live and self.stop_event.is_set():
                            stopped = True
                        break

                    should_process = (
                        source_frames % self.config.frame_interval == 0
                    )
                    source_frames += 1
                    if not should_process:
                        continue

                    result = pipeline.process_frame(
                        packet.frame,
                        frame_index=packet.frame_index,
                        video_time_ms=packet.video_time_ms,
                    )
                    last_frame_index = packet.frame_index
                    last_video_time_ms = packet.video_time_ms
                    annotated = visualizer.draw_tracked(
                        packet.frame,
                        result.display_tracks,
                    )
                    annotated = visualizer.draw_roi(
                        annotated,
                        roi,
                        door_line=roi.door_line,
                    )
                    self._publish_frame(annotated)
                    processed_frames += 1

                    now = time.monotonic()
                    websocket_interval = (
                        self.config.websocket_result_interval_ms / 1000.0
                    )
                    if (
                        now - last_websocket_publish
                        >= websocket_interval
                    ):
                        self._publish_detection_result(
                            result,
                            state_machine,
                        )
                        last_websocket_publish = now

                    self._persist_event_transitions(
                        db,
                        task_id=task.id,
                        source_id=source.id,
                        transitions=result.events,
                        annotated_frame=annotated,
                        source_snapshot=source_snapshot,
                    )

                    if now - last_commit >= self.config.db_commit_interval_seconds:
                        task.processed_frames = processed_frames
                        if expected_processed is None:
                            task.progress = 0
                        else:
                            task.progress = min(
                                99,
                                int(processed_frames * 100 / expected_processed),
                            )
                        db.commit()
                        self._publish_status(
                            "running",
                            progress=task.progress,
                        )
                        last_commit = now

        finally:
            if is_live:
                source.status = "offline"
                db.commit()
            if processed_frames:
                try:
                    terminal_transitions = pipeline.finish(
                        frame_index=last_frame_index,
                        video_time_ms=last_video_time_ms,
                    )
                    self._persist_event_transitions(
                        db,
                        task_id=task.id,
                        source_id=source.id,
                        transitions=terminal_transitions,
                        annotated_frame=None,
                        source_snapshot=source_snapshot,
                    )
                except Exception:
                    db.rollback()
                    logger.exception(
                        "结束未完成事件失败: task_id=%s",
                        self.task_id,
                    )
            pipeline.close()

        if is_live:
            final_status = "stopped"
            final_progress = 0
        else:
            final_status = "stopped" if stopped else "completed"
            final_progress = (
                min(
                    99,
                    int(processed_frames * 100 / (expected_processed or 1)),
                )
                if stopped
                else 100
            )
        self._finish(
            db,
            task,
            status=final_status,
            progress=final_progress,
            processed_frames=processed_frames,
        )
        self._publish_status(
            final_status,
            progress=final_progress,
        )

    def _persist_event_transitions(
        self,
        db: Session,
        *,
        task_id: int,
        source_id: int,
        transitions,
        annotated_frame,
        source_snapshot: SourceSnapshot,
    ) -> None:
        for transition in transitions:
            stored_event = self.entry_event_service.persist(
                db,
                task_id=task_id,
                monitoring_point_id=source_id,
                transition=transition,
                source_snapshot=source_snapshot,
            )
            self.event_bus.publish(
                task_id,
                self._message(
                    "detection_event",
                    {
                        "event_id": stored_event.id,
                        "event_key": stored_event.event_key,
                        "action": transition.action.value,
                        "status": stored_event.status,
                        "track_id": stored_event.track_id,
                        "direction": stored_event.direction,
                        "frame_index": transition.frame_index,
                        "video_time_ms": transition.video_time_ms,
                    },
                ),
            )
            if transition.action == EventAction.CONFIRMED:
                if annotated_frame is None:
                    raise DetectionWorkerError("确认事件缺少告警截图帧")
                self.alarm_service.create_provisional(
                    db,
                    task_id=task_id,
                    monitoring_point_id=source_id,
                    event_record=stored_event,
                    transition=transition,
                    annotated_frame=annotated_frame,
                    source_snapshot=source_snapshot,
                )
            elif transition.action == EventAction.EFFECTIVE:
                self.alarm_service.mark_effective(db, event_record=stored_event)
                for outbox in list_pending(db, task_id=task_id):
                    delivered = self.event_bus.publish(task_id, self._alarm_message(outbox.payload))
                    if delivered:
                        mark_sent(db, outbox)
            elif transition.action == EventAction.REVOKED:
                self.alarm_service.mark_revoked(db, event_record=stored_event)

    @staticmethod
    def _alarm_message(payload: dict) -> dict:
        return {
            "type": "alarm",
            "version": 1,
            "task_id": payload["task_id"],
            "data": payload,
        }

    def _finish(
        self,
        db: Session,
        task: DetectionTask,
        *,
        status: str,
        progress: int,
        error_message: str | None = None,
        processed_frames: int | None = None,
    ) -> None:
        task.status = status
        task.progress = max(0, min(100, progress))
        if processed_frames is not None:
            task.processed_frames = processed_frames
        task.error_message = error_message
        task.end_time = utc_now()
        db.commit()

    def _publish_frame(self, frame) -> None:
        success, encoded = cv2.imencode(
            ".jpg",
            frame,
            [
                cv2.IMWRITE_JPEG_QUALITY,
                self.config.alarm_jpeg_quality,
            ],
        )
        if not success:
            raise DetectionWorkerError("MJPEG 帧 JPEG 编码失败")
        self._frame_buffer.publish_jpeg(encoded.tobytes())

    def _publish_detection_result(
        self,
        result,
        state_machine: ViolationStateMachine,
    ) -> None:
        tracks = []
        for track in result.display_tracks:
            state = state_machine.state_for(track.track_id)
            tracks.append(
                {
                    "track_id": track.track_id,
                    "class_id": track.class_id,
                    "class_name": track.class_name,
                    "confidence": track.confidence,
                    "is_lost": track.is_lost,
                    "bbox": asdict(track.bbox),
                    "violation_state": (
                        state.value if state is not None else None
                    ),
                    "alarm_active": state
                    in {
                        ViolationState.ALARM,
                        ViolationState.LEAVING,
                    },
                }
            )
        self.event_bus.publish(
            self.task_id,
            self._message(
                "detection_result",
                {
                    "frame_index": result.frame_index,
                    "video_time_ms": result.video_time_ms,
                    "inference_ms": result.inference_ms,
                    "tracks": tracks,
                },
            ),
        )

    def _publish_status(
        self,
        status: str,
        *,
        progress: int,
        error_message: str | None = None,
    ) -> None:
        self.event_bus.publish(
            self.task_id,
            self._message(
                "task_status",
                {
                    "status": status,
                    "progress": progress,
                    "error_message": error_message,
                },
            ),
        )

    def _message(self, message_type: str, data: dict) -> dict:
        return {
            "type": message_type,
            "version": 1,
            "task_id": self.task_id,
            "timestamp": utc_now().isoformat() + "Z",
            "data": data,
        }

