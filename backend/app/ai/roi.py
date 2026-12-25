from dataclasses import dataclass, field
from enum import Enum
from threading import Lock
from typing import Any, Iterable

import cv2
import numpy as np

from app.ai.types import BoundingBox


class RoiValidationError(ValueError):
    """Raised when normalized polygon coordinates are invalid."""


class DoorZone(str, Enum):
    OUTSIDE = "outside"
    BOUNDARY = "boundary"
    INSIDE = "inside"


@dataclass(frozen=True, slots=True)
class RoiEvaluation:
    center_inside: bool
    overlap_ratio: float
    is_hit: bool


@dataclass(frozen=True, slots=True)
class DoorLineRegion:
    start: tuple[float, float]
    end: tuple[float, float]
    margin: float = 0.015

    def __post_init__(self) -> None:
        try:
            start = (float(self.start[0]), float(self.start[1]))
            end = (float(self.end[0]), float(self.end[1]))
            margin = float(self.margin)
        except (IndexError, TypeError, ValueError) as exc:
            raise RoiValidationError(
                "门线端点必须包含两个数值坐标"
            ) from exc
        if any(
            value < 0.0 or value > 1.0
            for point in (start, end)
            for value in point
        ):
            raise RoiValidationError("门线归一化坐标必须位于 0 到 1")
        if abs(start[0] - end[0]) + abs(start[1] - end[1]) < 1e-6:
            raise RoiValidationError("门线两个端点不能重合")
        if not 0.0 <= margin <= 0.25:
            raise RoiValidationError("门线迟滞带必须位于 0 到 0.25")
        object.__setattr__(self, "start", start)
        object.__setattr__(self, "end", end)
        object.__setattr__(self, "margin", margin)

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "DoorLineRegion":
        if "start" not in payload or "end" not in payload:
            raise RoiValidationError("门线配置必须包含 start 和 end")
        return cls(
            start=payload["start"],
            end=payload["end"],
            margin=float(payload.get("margin", 0.015)),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "start": list(self.start),
            "end": list(self.end),
            "margin": self.margin,
        }


@dataclass(frozen=True, slots=True)
class DoorLineEvaluation:
    zone: DoorZone
    signed_distance: float
    reference_point: tuple[float, float]
    reference_inside_roi: bool
    is_inside: bool

    @property
    def is_outside(self) -> bool:
        return self.zone == DoorZone.OUTSIDE


@dataclass(frozen=True, slots=True)
class RoiRegion:
    points: tuple[tuple[float, float], ...]
    min_overlap: float = 0.15
    door_line: DoorLineRegion | None = None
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
        if self.door_line is not None:
            moments = cv2.moments(polygon)
            if abs(float(moments["m00"])) < 1e-9:
                raise RoiValidationError("ROI 面积无效，无法校验门线")
            centroid_x = float(moments["m10"] / moments["m00"])
            centroid_y = float(moments["m01"] / moments["m00"])
            line_x = self.door_line.end[0] - self.door_line.start[0]
            line_y = self.door_line.end[1] - self.door_line.start[1]
            line_length = float(np.hypot(line_x, line_y))
            centroid_cross = line_x * (
                centroid_y - self.door_line.start[1]
            ) - line_y * (centroid_x - self.door_line.start[0])
            if abs(centroid_cross) / line_length < 1e-4:
                raise RoiValidationError("门线不能穿过 ROI 中心")
        object.__setattr__(self, "points", normalized)

    @classmethod
    def from_iterable(
        cls,
        points: Iterable[Iterable[float]],
        *,
        min_overlap: float = 0.15,
        door_line: DoorLineRegion | None = None,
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
        return cls(
            points=normalized_points,
            min_overlap=min_overlap,
            door_line=door_line,
        )

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "RoiRegion":
        if "points" not in payload:
            raise RoiValidationError("ROI JSON 缺少 points")
        raw_door_line = payload.get("door_line")
        if raw_door_line is None:
            door_line = None
        elif isinstance(raw_door_line, DoorLineRegion):
            door_line = raw_door_line
        elif isinstance(raw_door_line, dict):
            door_line = DoorLineRegion.from_dict(raw_door_line)
        else:
            raise RoiValidationError("door_line 必须是对象")
        return cls.from_iterable(
            payload["points"],
            min_overlap=float(payload.get("min_overlap", 0.15)),
            door_line=door_line,
        )

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "points": [list(point) for point in self.points],
            "min_overlap": self.min_overlap,
        }
        if self.door_line is not None:
            payload["door_line"] = self.door_line.to_dict()
        return payload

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

    def contains_point(
        self,
        x: float,
        y: float,
        frame_width: int,
        frame_height: int,
    ) -> bool:
        polygon = self.pixel_points(frame_width, frame_height)
        return (
            cv2.pointPolygonTest(
                polygon,
                (float(x), float(y)),
                False,
            )
            >= 0
        )

    def evaluate_door_line(
        self,
        bbox: BoundingBox,
        frame_width: int,
        frame_height: int,
    ) -> DoorLineEvaluation:
        if self.door_line is None:
            raise RoiValidationError("当前 ROI 未配置门线")
        if frame_width <= 1 or frame_height <= 1:
            raise RoiValidationError("视频帧尺寸无效")

        polygon = self.pixel_points(frame_width, frame_height)
        moments = cv2.moments(polygon)
        if abs(float(moments["m00"])) < 1e-6:
            raise RoiValidationError("ROI 面积无效，无法确定轿厢内侧")
        centroid_x = float(moments["m10"] / moments["m00"])
        centroid_y = float(moments["m01"] / moments["m00"])

        start_x = self.door_line.start[0] * (frame_width - 1)
        start_y = self.door_line.start[1] * (frame_height - 1)
        end_x = self.door_line.end[0] * (frame_width - 1)
        end_y = self.door_line.end[1] * (frame_height - 1)
        line_x = end_x - start_x
        line_y = end_y - start_y
        line_length = float(np.hypot(line_x, line_y))
        if line_length < 1e-6:
            raise RoiValidationError("门线像素长度无效")

        centroid_cross = line_x * (centroid_y - start_y) - line_y * (
            centroid_x - start_x
        )
        if abs(centroid_cross) / line_length < 1.0:
            raise RoiValidationError("门线不能穿过 ROI 中心")
        inside_sign = 1.0 if centroid_cross > 0 else -1.0

        reference_x = (bbox.x1 + bbox.x2) / 2.0
        reference_y = bbox.y2
        reference_cross = line_x * (reference_y - start_y) - line_y * (
            reference_x - start_x
        )
        scale = float(min(frame_width, frame_height))
        signed_distance = (
            reference_cross / line_length / scale * inside_sign
        )
        margin = self.door_line.margin
        if signed_distance > margin:
            zone = DoorZone.INSIDE
        elif signed_distance < -margin:
            zone = DoorZone.OUTSIDE
        else:
            zone = DoorZone.BOUNDARY

        reference_inside_roi = self.contains_point(
            reference_x,
            reference_y,
            frame_width,
            frame_height,
        )
        return DoorLineEvaluation(
            zone=zone,
            signed_distance=float(signed_distance),
            reference_point=(float(reference_x), float(reference_y)),
            reference_inside_roi=reference_inside_roi,
            is_inside=zone == DoorZone.INSIDE and reference_inside_roi,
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

