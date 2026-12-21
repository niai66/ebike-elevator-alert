import argparse
import json
from collections import Counter
from pathlib import Path
import sys
import time

import cv2


BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from app.ai.detector import DetectorError, YoloDetector  # noqa: E402
from app.ai.visualizer import DetectionVisualizer  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.core.runtime import PROJECT_ROOT  # noqa: E402
from app.video.base import VideoSourceError  # noqa: E402
from app.video.file_source import FileVideoSource  # noqa: E402


def parse_args() -> argparse.Namespace:
    settings = get_settings()
    parser = argparse.ArgumentParser(description="本地视频 YOLO 检测")
    parser.add_argument("--video", type=Path, required=True)
    parser.add_argument(
        "--model",
        default=settings.yolo_model_path,
    )
    parser.add_argument("--output", type=Path)
    parser.add_argument("--confidence", type=float, default=settings.yolo_confidence)
    parser.add_argument("--iou", type=float, default=settings.yolo_iou)
    parser.add_argument("--image-size", type=int, default=settings.yolo_image_size)
    parser.add_argument("--device", default=settings.yolo_device)
    parser.add_argument(
        "--classes",
        nargs="+",
        help="仅保留指定类别，例如 bicycle motorcycle",
    )
    parser.add_argument("--frame-interval", type=int, default=1)
    parser.add_argument("--max-frames", type=int)
    parser.add_argument("--summary-json", type=Path)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.frame_interval < 1:
        raise SystemExit("--frame-interval 必须大于等于 1")

    video_path = args.video.expanduser().resolve()
    output_path = (
        args.output.expanduser().resolve()
        if args.output
        else PROJECT_ROOT / "uploads/videos" / f"detected_{video_path.stem}.mp4"
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)

    try:
        detector = YoloDetector(
            args.model,
            confidence=args.confidence,
            iou=args.iou,
            image_size=args.image_size,
            device=args.device,
            allowed_class_names=set(args.classes) if args.classes else None,
        )
        visualizer = DetectionVisualizer()

        with FileVideoSource(video_path) as source:
            metadata = source.metadata
            output_fps = metadata.fps / args.frame_interval
            writer = _create_writer(output_path, output_fps, metadata.width, metadata.height)
            processed_frames = 0
            source_frames = 0
            inference_total_ms = 0.0
            class_counts: Counter[str] = Counter()
            started_at = time.perf_counter()

            try:
                while True:
                    packet = source.read()
                    if packet is None:
                        break

                    should_process = source_frames % args.frame_interval == 0
                    source_frames += 1
                    if not should_process:
                        continue

                    result = detector.detect(packet.frame)
                    annotated = visualizer.draw(packet.frame, result)
                    writer.write(annotated)
                    processed_frames += 1
                    inference_total_ms += result.inference_ms
                    class_counts.update(
                        detection.class_name
                        for detection in result.detections
                    )

                    if processed_frames % 100 == 0:
                        print(
                            f"已处理 {processed_frames} 帧，"
                            f"来源帧 {source_frames}",
                            flush=True,
                        )

                    if args.max_frames and processed_frames >= args.max_frames:
                        break
            finally:
                writer.release()

    except (VideoSourceError, DetectorError) as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(2) from exc

    if processed_frames == 0:
        output_path.unlink(missing_ok=True)
        raise SystemExit("没有处理到任何视频帧")

    elapsed_seconds = time.perf_counter() - started_at
    summary = {
        "video": str(video_path),
        "output": str(output_path),
        "model": detector.model_reference,
        "processed_frames": processed_frames,
        "source_frames_read": source_frames,
        "elapsed_seconds": round(elapsed_seconds, 3),
        "processing_fps": round(processed_frames / elapsed_seconds, 3),
        "average_inference_ms": round(
            inference_total_ms / processed_frames,
            3,
        ),
        "detections_by_class": dict(sorted(class_counts.items())),
        "classes": detector.class_names,
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))

    if args.summary_json:
        summary_path = args.summary_json.expanduser().resolve()
        summary_path.parent.mkdir(parents=True, exist_ok=True)
        summary_path.write_text(
            json.dumps(summary, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )


def _create_writer(
    path: Path,
    fps: float,
    width: int,
    height: int,
) -> cv2.VideoWriter:
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(
        str(path),
        fourcc,
        fps if fps > 0 else 25.0,
        (width, height),
    )
    if not writer.isOpened():
        writer.release()
        raise VideoSourceError(f"无法创建输出视频: {path}")
    return writer


if __name__ == "__main__":
    main()

