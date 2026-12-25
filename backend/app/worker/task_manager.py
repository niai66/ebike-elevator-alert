from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass
import logging
from threading import Event, Lock
import time

import numpy as np
from sqlalchemy import update

from app.ai.detector import YoloDetector, resolve_model_reference
from app.core.config import Settings
from app.db.session import get_session_factory
from app.models.detection_task import DetectionTask
from app.models.monitoring_point import MonitoringPoint
from app.realtime.events import WebSocketEventBus
from app.realtime.frames import FrameRegistry
from app.services.file_storage import FileStorageService
from app.utils.time import utc_now
from app.worker.config import WorkerRuntimeConfig
from app.worker.detection_worker import DetectionWorker


logger = logging.getLogger(__name__)


class TaskCapacityError(RuntimeError):
    """Raised when the manager cannot accept another task."""


@dataclass(slots=True)
class _ManagedTask:
    task_id: int
    config: WorkerRuntimeConfig
    stop_event: Event
    future: Future | None = None


class DetectionTaskManager:
    def __init__(
        self,
        *,
        settings: Settings,
        event_bus: WebSocketEventBus,
        frame_registry: FrameRegistry,
    ) -> None:
        self.settings = settings
        self.event_bus = event_bus
        self.frame_registry = frame_registry
        self.storage = FileStorageService(settings)
        self._executor = ThreadPoolExecutor(
            max_workers=settings.max_concurrent_detection_tasks,
            thread_name_prefix="detection-worker",
        )
        self._lock = Lock()
        self._jobs: dict[int, _ManagedTask] = {}
        self._detector: YoloDetector | None = None
        self._detector_lock = Lock()
        self._detector_warmed = False
        self._warmup_elapsed_seconds: float | None = None

    @property
    def model_ready(self) -> bool:
        with self._detector_lock:
            return self._detector_warmed

    def warm_up(self) -> float:
        """Load the model and initialize the inference backend once."""
        started = time.perf_counter()
        with self._detector_lock:
            if self._detector_warmed:
                return self._warmup_elapsed_seconds or 0.0

            model_reference = resolve_model_reference(
                self.settings.yolo_model_path
            )
            logger.info(
                "开始预热检测模型: model=%s device=%s image_size=%s",
                model_reference,
                self.settings.yolo_device,
                self.settings.yolo_image_size,
            )
            detector = self._create_detector(
                model_reference=model_reference,
                device=self.settings.yolo_device,
            )
            warmup_frame = np.zeros(
                (
                    self.settings.yolo_image_size,
                    self.settings.yolo_image_size,
                    3,
                ),
                dtype=np.uint8,
            )
            detector.detect(warmup_frame)
            self._detector_warmed = True
            self._warmup_elapsed_seconds = time.perf_counter() - started

        logger.info(
            "检测模型预热完成: elapsed=%.3fs",
            self._warmup_elapsed_seconds,
        )
        return self._warmup_elapsed_seconds

    def start_task(
        self,
        task_id: int,
        config: WorkerRuntimeConfig,
    ) -> None:
        with self._lock:
            if len(self._jobs) >= self.settings.max_pending_detection_tasks:
                raise TaskCapacityError("检测任务队列已满")
            if task_id in self._jobs:
                raise TaskCapacityError("检测任务已经启动")
            job = _ManagedTask(
                task_id=task_id,
                config=config,
                stop_event=Event(),
            )
            self._jobs[task_id] = job
            job.future = self._executor.submit(self._run_task, job)
            job.future.add_done_callback(
                lambda future, managed=job: self._on_done(managed, future)
            )

    def stop_task(self, task_id: int) -> bool:
        with self._lock:
            job = self._jobs.get(task_id)
            if job is None:
                return False
            job.stop_event.set()
            future = job.future

        if future is not None and future.cancel():
            self._set_database_status(task_id, "stopped")
            self.frame_registry.remove(task_id)
            with self._lock:
                self._jobs.pop(task_id, None)
            return True

        self._set_database_status(task_id, "stopping")
        return True

    def is_active(self, task_id: int) -> bool:
        with self._lock:
            return task_id in self._jobs

    def get_active_task_ids(self) -> list[int]:
        with self._lock:
            return list(self._jobs)

    def recover_interrupted_tasks(self) -> int:
        session = get_session_factory()()
        try:
            result = session.execute(
                update(DetectionTask)
                .where(
                    DetectionTask.status.in_(
                        ("pending", "queued", "running", "stopping")
                    )
                )
                .values(
                    status="failed",
                    error_message="服务重启，任务已中断",
                    end_time=utc_now(),
                )
            )
            session.commit()
            session.execute(
                update(MonitoringPoint)
                .where(MonitoringPoint.source_type == "rtsp")
                .values(status="offline", last_seen_time=None)
            )
            session.commit()
            return int(result.rowcount or 0)
        except Exception:
            session.rollback()
            logger.exception("恢复中断检测任务失败")
            return 0
        finally:
            session.close()

    def shutdown(self) -> None:
        with self._lock:
            jobs = list(self._jobs.values())
        for job in jobs:
            job.stop_event.set()
        self._executor.shutdown(wait=False, cancel_futures=True)
        self.frame_registry.close_all()

    def _run_task(self, job: _ManagedTask) -> None:
        try:
            detector = self._get_detector(job.config)
            worker = DetectionWorker(
                task_id=job.task_id,
                config=job.config,
                detector=detector,
                stop_event=job.stop_event,
                session_factory=get_session_factory(),
                storage=self.storage,
                event_bus=self.event_bus,
                frame_registry=self.frame_registry,
            )
            worker.run()
        except Exception as exc:
            message = str(exc) or exc.__class__.__name__
            logger.exception("检测任务启动失败: task_id=%s", job.task_id)
            self._set_database_status(
                job.task_id,
                "failed",
                error_message=message[:500],
            )
            self.event_bus.publish(
                job.task_id,
                {
                    "type": "error",
                    "version": 1,
                    "task_id": job.task_id,
                    "timestamp": utc_now().isoformat() + "Z",
                    "data": {"message": message[:500]},
                },
            )
            raise
        finally:
            self.frame_registry.remove(job.task_id)

    def _get_detector(self, config: WorkerRuntimeConfig) -> YoloDetector:
        with self._detector_lock:
            if self._detector is None:
                model_reference = resolve_model_reference(
                    config.model_path
                )
                self._create_detector(
                    model_reference,
                    device=config.device,
                )
            return self._detector

    def _create_detector(
        self,
        model_reference: str,
        *,
        device: str,
    ) -> YoloDetector:
        if self._detector is None:
            self._detector = YoloDetector(
                model_reference,
                confidence=self.settings.yolo_confidence,
                iou=self.settings.yolo_iou,
                image_size=self.settings.yolo_image_size,
                device=device,
            )
        return self._detector

    def _set_database_status(
        self,
        task_id: int,
        status: str,
        *,
        error_message: str | None = None,
    ) -> None:
        session = get_session_factory()()
        try:
            task = session.get(DetectionTask, task_id)
            if task is None:
                return
            task.status = status
            if status in {"stopped", "failed", "completed"}:
                task.end_time = utc_now()
            if error_message is not None:
                task.error_message = error_message
            session.commit()
        except Exception:
            session.rollback()
            logger.exception("更新检测任务状态失败: task_id=%s", task_id)
        finally:
            session.close()

    def _on_done(self, job: _ManagedTask, future: Future) -> None:
        with self._lock:
            self._jobs.pop(job.task_id, None)
        if future.cancelled():
            return
        try:
            future.result()
        except Exception:
            logger.exception("检测任务线程异常: task_id=%s", job.task_id)

