import cv2
import numpy as np

from app.ai.roi import DoorLineRegion, RoiRegion
from app.ai.tracking import TrackedDetection
from app.ai.types import Detection, DetectionResult


class DetectionVisualizer:
    def __init__(self, class_labels: dict[str, str] | None = None) -> None:
        self.class_labels = class_labels or {}

    def draw(
        self,
        frame: np.ndarray,
        result: DetectionResult,
    ) -> np.ndarray:
        output = frame.copy()
        for detection in result.detections:
            self._draw_detection(output, detection)
        return output

    def draw_tracked(
        self,
        frame: np.ndarray,
        tracks: list[TrackedDetection],
    ) -> np.ndarray:
        output = frame.copy()
        for track in tracks:
            detection = Detection(
                class_id=track.class_id,
                class_name=track.class_name,
                confidence=track.confidence,
                bbox=track.bbox,
            )
            self._draw_detection(
                output,
                detection,
                is_lost=track.is_lost,
            )
            cv2.putText(
                output,
                f"ID {track.track_id}{' LOST' if track.is_lost else ''}",
                (
                    round(track.bbox.x1) + 5,
                    min(output.shape[0] - 5, round(track.bbox.y1) + 20),
                ),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.55,
                (190, 190, 190) if track.is_lost else (255, 255, 255),
                2,
                cv2.LINE_AA,
            )
        return output

    @staticmethod
    def draw_roi(
        frame: np.ndarray,
        roi: RoiRegion,
        color: tuple[int, int, int] = (45, 180, 230),
        door_line: DoorLineRegion | None = None,
    ) -> np.ndarray:
        output = frame.copy()
        height, width = output.shape[:2]
        polygon = roi.pixel_points(width, height)
        cv2.polylines(
            output,
            [polygon],
            isClosed=True,
            color=color,
            thickness=2,
            lineType=cv2.LINE_AA,
        )
        cv2.putText(
            output,
            "Elevator ROI",
            tuple(polygon[0]),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            color,
            1,
            cv2.LINE_AA,
        )
        active_door_line = door_line or roi.door_line
        if active_door_line is not None:
            start = (
                round(active_door_line.start[0] * (width - 1)),
                round(active_door_line.start[1] * (height - 1)),
            )
            end = (
                round(active_door_line.end[0] * (width - 1)),
                round(active_door_line.end[1] * (height - 1)),
            )
            line_color = (40, 170, 255)
            cv2.line(
                output,
                start,
                end,
                line_color,
                thickness=3,
                lineType=cv2.LINE_AA,
            )
            for point in (start, end):
                cv2.circle(output, point, 5, line_color, thickness=-1)
            cv2.putText(
                output,
                "Door line",
                (start[0] + 8, max(18, start[1] - 8)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.55,
                line_color,
                1,
                cv2.LINE_AA,
            )
        return output

    def _draw_detection(
        self,
        frame: np.ndarray,
        detection: Detection,
        *,
        is_lost: bool = False,
    ) -> None:
        bbox = detection.bbox
        color = (
            (145, 145, 145)
            if is_lost
            else self._color_for_class(detection.class_id)
        )
        p1 = (round(bbox.x1), round(bbox.y1))
        p2 = (round(bbox.x2), round(bbox.y2))
        cv2.rectangle(frame, p1, p2, color, thickness=2)

        class_name = self.class_labels.get(
            detection.class_name,
            detection.class_name,
        )
        label = (
            f"{class_name} {detection.confidence:.2f}"
            + (" LOST" if is_lost else "")
        )
        (text_width, text_height), baseline = cv2.getTextSize(
            label,
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            1,
        )
        label_top = max(0, p1[1] - text_height - baseline - 8)
        cv2.rectangle(
            frame,
            (p1[0], label_top),
            (p1[0] + text_width + 10, p1[1]),
            color,
            thickness=-1,
        )
        cv2.putText(
            frame,
            label,
            (p1[0] + 5, p1[1] - baseline - 4),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            (255, 255, 255),
            1,
            cv2.LINE_AA,
        )

    @staticmethod
    def _color_for_class(class_id: int) -> tuple[int, int, int]:
        palette = (
            (58, 162, 239),
            (75, 181, 67),
            (60, 76, 231),
            (192, 128, 255),
            (33, 188, 207),
        )
        return palette[class_id % len(palette)]

