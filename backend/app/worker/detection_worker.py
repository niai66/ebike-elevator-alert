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
    ViolationRuleConfig,
    ViolationState,
    ViolationStateMachine,
)
from app.ai.visualizer import DetectionVisualizer
from app.models.detection_record import DetectionRecord
from app.models.detection_task import DetectionTask
from app.models.video_source import VideoSource
from app.realtime.events import WebSocketEventBus
from app.realtime.frames import FrameRegistry
from app.services.alarm_event_service import AlarmEventService
from app.services.file_storage import FileStorageService
from app.utils.time import utc_now
from app.video.base import VideoSourceError
from app.video.file_source import FileVideoSource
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
        self.alarm_event_service = AlarmEventService(storage)
        self._frame_buffer = frame_registry.get_or_create(task_id)

    def run(self) -> None:
        db = self.session_factory()
        task: DetectionTask | None = None
        try:
            task, source = self._load_task_and_source(db)
            self._mark_running(db, task)
            self._publish_status("running", progress=0)

            if self.stop_event.is_set():
                self._finish(db, task, status="stopped", progress=0)
                self._publish_status("stopped", progress=0)
                return

            self._execute_detection(db, task, source)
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
    ) -> tuple[DetectionTask, VideoSource]:
        task = db.get(DetectionTask, self.task_id)
        if task is None:
            raise DetectionWorkerError("检测任务不存在")
        source = db.get(VideoSource, task.source_id)
        if source is None:
            raise DetectionWorkerError("视频源不存在")
        if source.source_type != "file" or not source.storage_path:
            raise DetectionWorkerError("当前仅支持已上传的本地视频文件")
        return task, source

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
    ) -> None:
        if not source.roi_config:
            raise DetectionWorkerError("视频源尚未配置 ROI")
        roi = RoiRegion.from_dict(source.roi_config)
        video_path = self.storage.resolve_video_path(source.storage_path or "")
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
        last_websocket_publish = 0.0
        last_commit = time.monotonic()

        try:
            with FileVideoSource(video_path) as video:
                metadata = video.metadata
                task.total_frames = metadata.total_frames
                db.commit()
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
                    annotated = visualizer.draw_tracked(
                        packet.frame,
                        result.display_tracks,
                    )
                    annotated = visualizer.draw_roi(annotated, roi)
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

                    self._sample_detection_records(
                        db,
                        task_id=task.id,
                        result=result,
                        roi=roi,
                        state_machine=state_machine,
                        frame_width=annotated.shape[1],
                        frame_height=annotated.shape[0],
                        processed_frames=processed_frames,
                    )
                    for event in result.events:
                        alarm = self.alarm_event_service.persist(
                            db,
                            task_id=task.id,
                            source_id=source.id,
                            event=event,
                            annotated_frame=annotated,
                        )
                        if alarm is not None:
                            self.event_bus.publish(
                                task.id,
                                self._message(
                                    "alarm",
                                    {
                                        "alarm_id": alarm.id,
                                        "event_key": alarm.event_key,
                                        "track_id": alarm.track_id,
                                        "class_name": alarm.class_name,
                                        "confidence": float(alarm.confidence),
                                        "image_path": alarm.image_path,
                                        "alarm_time": alarm.alarm_time.isoformat()
                                        + "Z",
                                    },
                                ),
                            )

                    if now - last_commit >= self.config.db_commit_interval_seconds:
                        task.processed_frames = processed_frames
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
            pipeline.close()

        final_status = "stopped" if stopped else "completed"
        final_progress = (
            min(99, int(processed_frames * 100 / expected_processed))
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

    def _sample_detection_records(
        self,
        db: Session,
        *,
        task_id: int,
        result,
        roi: RoiRegion,
        state_machine: ViolationStateMachine,
        frame_width: int,
        frame_height: int,
        processed_frames: int,
    ) -> None:
        if processed_frames % self.config.detection_record_interval != 0:
            return
        for track in result.tracks:
            if track.class_name not in self.config.target_classes:
                continue
            evaluation = roi.evaluate(
                track.bbox,
                frame_width,
                frame_height,
            )
            state = state_machine.state_for(track.track_id)
            db.add(
                DetectionRecord(
                    task_id=task_id,
                    frame_index=result.frame_index,
                    video_time_ms=result.video_time_ms,
                    track_id=track.track_id,
                    class_name=track.class_name,
                    confidence=track.confidence,
                    bbox=asdict(track.bbox),
                    in_roi=evaluation.is_hit,
                    violation_state=state.value if state is not None else None,
                )
            )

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
                    "alarm_active": state == ViolationState.ALARM,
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

