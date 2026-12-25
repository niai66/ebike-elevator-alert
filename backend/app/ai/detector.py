from pathlib import Path
from threading import Lock
from typing import Any, Callable

import numpy as np

from app.ai.class_names import normalize_class_name
from app.ai.types import BoundingBox, Detection, DetectionResult
from app.core.runtime import PROJECT_ROOT, configure_ml_runtime


class DetectorError(RuntimeError):
    """Raised when model loading or inference fails."""


def resolve_model_reference(model_reference: str | Path) -> str:
    path = Path(model_reference).expanduser()
    if path.is_absolute():
        if path.is_file():
            return str(path)
        raise DetectorError(f"模型权重不存在: {path}")

    project_candidate = PROJECT_ROOT / path
    if project_candidate.is_file():
        return str(project_candidate)

    if path.parent == Path("."):
        # Bare names such as elevator_yolov8n-best.pt are resolved or downloaded by Ultralytics.
        return str(path)

    raise DetectorError(f"模型权重不存在: {project_candidate}")


def _create_ultralytics_model(reference: str) -> Any:
    configure_ml_runtime()
    from ultralytics import YOLO

    return YOLO(reference)


class YoloDetector:
    def __init__(
        self,
        model_reference: str | Path,
        *,
        confidence: float = 0.50,
        iou: float = 0.45,
        image_size: int = 640,
        device: str = "0",
        allowed_class_names: set[str] | None = None,
        model_factory: Callable[[str], Any] | None = None,
    ) -> None:
        if not 0.0 <= confidence <= 1.0:
            raise ValueError("confidence 必须位于 0 到 1 之间")
        if not 0.0 <= iou <= 1.0:
            raise ValueError("iou 必须位于 0 到 1 之间")
        if image_size <= 0:
            raise ValueError("image_size 必须大于 0")

        configure_ml_runtime()
        self.model_reference = resolve_model_reference(model_reference)
        factory = model_factory or _create_ultralytics_model
        self._model = factory(self.model_reference)
        self.confidence = confidence
        self.iou = iou
        self.image_size = image_size
        self.device = device
        self.allowed_class_names = (
            {
                normalize_class_name(class_name)
                for class_name in allowed_class_names
            }
            if allowed_class_names is not None
            else None
        )
        self._inference_lock = Lock()
        self.class_names = {
            int(class_id): normalize_class_name(str(class_name))
            for class_id, class_name in getattr(self._model, "names", {}).items()
        }

    def detect(
        self,
        frame: np.ndarray,
        *,
        confidence: float | None = None,
        iou: float | None = None,
        image_size: int | None = None,
    ) -> DetectionResult:
        if frame is None or frame.size == 0:
            raise DetectorError("检测输入帧为空")
        confidence = self.confidence if confidence is None else confidence
        iou = self.iou if iou is None else iou
        image_size = self.image_size if image_size is None else image_size
        if not 0.0 <= confidence <= 1.0:
            raise DetectorError("confidence 必须位于 0 到 1 之间")
        if not 0.0 <= iou <= 1.0:
            raise DetectorError("iou 必须位于 0 到 1 之间")
        if image_size <= 0:
            raise DetectorError("image_size 必须大于 0")

        try:
            with self._inference_lock:
                results = self._model.predict(
                    source=frame,
                    conf=confidence,
                    iou=iou,
                    imgsz=image_size,
                    device=self.device,
                    verbose=False,
                )
        except Exception as exc:
            raise DetectorError(f"YOLO 推理失败: {exc}") from exc

        if not results:
            return DetectionResult(
                image_width=frame.shape[1],
                image_height=frame.shape[0],
                detections=[],
            )

        result = results[0]
        detections = self._normalize_detections(result)
        speed = getattr(result, "speed", {}) or {}
        return DetectionResult(
            image_width=int(result.orig_shape[1]),
            image_height=int(result.orig_shape[0]),
            detections=detections,
            inference_ms=float(speed.get("inference", 0.0)),
        )

    def _normalize_detections(self, result: Any) -> list[Detection]:
        boxes = getattr(result, "boxes", None)
        if boxes is None or len(boxes) == 0:
            return []

        xyxy = boxes.xyxy.detach().cpu().tolist()
        confidences = boxes.conf.detach().cpu().tolist()
        class_ids = boxes.cls.detach().cpu().tolist()
        names = {
            int(class_id): str(class_name)
            for class_id, class_name in getattr(result, "names", {}).items()
        }

        detections: list[Detection] = []
        for coordinates, confidence, class_id_value in zip(
            xyxy,
            confidences,
            class_ids,
        ):
            class_id = int(class_id_value)
            class_name = normalize_class_name(
                names.get(
                    class_id,
                    self.class_names.get(class_id, str(class_id)),
                )
            )
            if (
                self.allowed_class_names is not None
                and class_name not in self.allowed_class_names
            ):
                continue

            detections.append(
                Detection(
                    class_id=class_id,
                    class_name=class_name,
                    confidence=float(confidence),
                    bbox=BoundingBox(
                        x1=float(coordinates[0]),
                        y1=float(coordinates[1]),
                        x2=float(coordinates[2]),
                        y2=float(coordinates[3]),
                    ),
                )
            )
        return detections

