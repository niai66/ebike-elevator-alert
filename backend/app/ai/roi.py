from dataclasses import dataclass, field
from threading import Lock
from typing import Any, Iterable

import cv2
import numpy as np

from app.ai.types import BoundingBox


class RoiValidationError(ValueError):
    """Raised when normalized polygon coordinates are invalid."""


@dataclass(frozen=True, slots=True)
class RoiEvaluation:
    center_inside: bool
    overlap_ratio: float
    is_hit: bool


@dataclass(frozen=True, slots=True)
class RoiRegion:
    points: tuple[tuple[float, float], ...]
    min_overlap: float = 0.15
    _mask_cache: dict[tuple[int, int], np.ndarray] = field(
        default_factory=dict,
        init=False,
        compare=False,
        repr=False,
    )
    _mask_lock: Lock = field(
        default_factory=Lock,
        init=False,
        compare=False,
        repr=False,
    )

    def __post_init__(self) -> None:
        try:
            normalized = tuple(
                (float(point[0]), float(point[1]))
                for point in self.points
            )
        except (IndexError, TypeError, ValueError) as exc:
            raise RoiValidationError(
                "每个 ROI 顶点必须包含两个数值坐标"
            ) from exc
        if len(normalized) < 3:
            raise RoiValidationError("ROI 至少需要 3 个顶点")
        if any(
            x < 0.0 or x > 1.0 or y < 0.0 or y > 1.0
            for x, y in normalized
        ):
            raise RoiValidationError("ROI 归一化坐标必须位于 0 到 1")
        if len(set(normalized)) != len(normalized):
            raise RoiValidationError("ROI 不能包含重复顶点")
        if not 0.0 <= self.min_overlap <= 1.0:
            raise RoiValidationError("min_overlap 必须位于 0 到 1")

        polygon = np.asarray(normalized, dtype=np.float32)
        if abs(float(cv2.contourArea(polygon))) < 1e-6:
            raise RoiValidationError("ROI 面积必须大于 0")
        object.__setattr__(self, "points", normalized)

    @classmethod
    def from_iterable(
        cls,
        points: Iterable[Iterable[float]],
        *,
        min_overlap: float = 0.15,
    ) -> "RoiRegion":
        try:
            normalized_points = tuple(
                (float(point[0]), float(point[1]))
                for point in points
            )
        except (IndexError, TypeError, ValueError) as exc:
            raise RoiValidationError(
                "每个 ROI 顶点必须包含两个数值坐标"
            ) from exc
        return cls(points=normalized_points, min_overlap=min_overlap)

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "RoiRegion":
        if "points" not in payload:
            raise RoiValidationError("ROI JSON 缺少 points")
        return cls.from_iterable(
            payload["points"],
            min_overlap=float(payload.get("min_overlap", 0.15)),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "points": [list(point) for point in self.points],
            "min_overlap": self.min_overlap,
        }

    def pixel_points(
        self,
        frame_width: int,
        frame_height: int,
    ) -> np.ndarray:
        if frame_width <= 1 or frame_height <= 1:
            raise RoiValidationError("视频帧尺寸无效")
        return np.asarray(
            [
                [
                    int(round(x * (frame_width - 1))),
                    int(round(y * (frame_height - 1))),
                ]
                for x, y in self.points
            ],
            dtype=np.int32,
        )

    def evaluate(
        self,
        bbox: BoundingBox,
        frame_width: int,
        frame_height: int,
        *,
        min_overlap: float | None = None,
    ) -> RoiEvaluation:
        polygon = self.pixel_points(frame_width, frame_height)
        center_x, center_y = bbox.center
        center_inside = (
            cv2.pointPolygonTest(
                polygon,
                (float(center_x), float(center_y)),
                False,
            )
            >= 0
        )

        x1 = max(0, min(frame_width, int(np.floor(bbox.x1))))
        y1 = max(0, min(frame_height, int(np.floor(bbox.y1))))
        x2 = max(0, min(frame_width, int(np.ceil(bbox.x2))))
        y2 = max(0, min(frame_height, int(np.ceil(bbox.y2))))
        bbox_area = max(0, x2 - x1) * max(0, y2 - y1)
        if bbox_area == 0:
            return RoiEvaluation(
                center_inside=center_inside,
                overlap_ratio=0.0,
                is_hit=center_inside,
            )

        mask = self._mask_for(frame_width, frame_height)
        overlap_pixels = int(
            cv2.countNonZero(mask[y1:y2, x1:x2])
        )
        overlap_ratio = overlap_pixels / bbox_area
        threshold = self.min_overlap if min_overlap is None else min_overlap
        if not 0.0 <= threshold <= 1.0:
            raise RoiValidationError("min_overlap 必须位于 0 到 1")

        return RoiEvaluation(
            center_inside=center_inside,
            overlap_ratio=float(overlap_ratio),
            is_hit=center_inside and overlap_ratio >= threshold,
        )

    def _mask_for(self, width: int, height: int) -> np.ndarray:
        key = (width, height)
        with self._mask_lock:
            cached = self._mask_cache.get(key)
            if cached is not None:
                return cached

            mask = np.zeros((height, width), dtype=np.uint8)
            cv2.fillPoly(
                mask,
                [self.pixel_points(width, height)],
                255,
            )
            self._mask_cache[key] = mask
            return mask

