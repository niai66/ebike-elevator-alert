import argparse
from dataclasses import asdict
import json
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
from app.ai.pipeline import DetectionPipeline  # noqa: E402
from app.ai.roi import RoiRegion, RoiValidationError  # noqa: E402
from app.ai.tracking import (  # noqa: E402
    ByteTrackConfig,
    ClassAwareByteTrackAdapter,
    TrackerError,
)
from app.ai.violation import (  # noqa: E402
    ViolationRuleConfig,
    ViolationStateMachine,
)
from app.ai.visualizer import DetectionVisualizer  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.core.runtime import PROJECT_ROOT  # noqa: E402
from app.video.base import VideoSourceError  # noqa: E402
from app.video.file_source import FileVideoSource  # noqa: E402


def parse_args() -> argparse.Namespace:
    settings = get_settings()
    parser = argparse.ArgumentParser(
        description="本地视频 YOLO + ByteTrack + ROI 违规判断"
    )
    parser.add_argument("--video", type=Path, required=True)
    parser.add_argument("--model", default=settings.yolo_model_path)
    parser.add_argument(
        "--roi",
        type=Path,
        default=PROJECT_ROOT / "backend/configs/roi.example.json",
    )
    parser.add_argument("--output", type=Path)
    parser.add_argument("--confidence", type=float, default=settings.yolo_confidence)
    parser.add_argument("--iou", type=float, default=settings.yolo_iou)
    parser.add_argument("--image-size", type=int, default=settings.yolo_image_size)
    parser.add_argument("--device", default=settings.yolo_device)
    parser.add_argument(
        "--classes",
        nargs="+",
        default=sorted(settings.target_class_names),
    )
    parser.add_argument(
        "--entry-frames",
        type=int,
        default=settings.violation_entry_frames,
    )
    parser.add_argument(
        "--exit-frames",
        type=int,
        default=settings.violation_exit_frames,
    )
    parser.add_argument(
        "--lost-grace-frames",
        type=int,
        default=settings.violation_lost_grace_frames,
    )
    parser.add_argument(
        "--alarm-cooldown-seconds",
        type=int,
        default=settings.alarm_cooldown_seconds,
    )
    parser.add_argument(
        "--alarm-confidence",
        type=float,
        default=settings.alarm_confidence_threshold,
    )
    parser.add_argument(
        "--detect-initial-inside",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="本地视频允许首个有效观测已经在轿厢内",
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
    roi_path = args.roi.expanduser().resolve()
    output_path = (
        args.output.expanduser().resolve()
        if args.output
        else PROJECT_ROOT / "uploads/videos" / f"pipeline_{video_path.stem}.mp4"
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)

    try:
        roi = RoiRegion.from_dict(
            json.loads(roi_path.read_text(encoding="utf-8"))
        )
    except (OSError, json.JSONDecodeError, RoiValidationError) as exc:
        print(f"ROI 配置错误: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc

    settings = get_settings()
    try:
        tracker_config = ByteTrackConfig(
            track_high_threshold=settings.byte_track_high_threshold,
            track_low_threshold=settings.byte_track_low_threshold,
            new_track_threshold=settings.byte_track_new_track_threshold,
        track_buffer=max(settings.byte_track_buffer, 90),
            match_threshold=settings.byte_track_match_threshold,
        )
        event_namespace = f"local:{video_path.stem}"
        state_machine = ViolationStateMachine(
            event_namespace=event_namespace,
            roi=roi,
            config=ViolationRuleConfig(
                candidate_class_names=frozenset(args.classes),
                entry_frames=args.entry_frames,
                exit_frames=args.exit_frames,
                lost_grace_frames=args.lost_grace_frames,
                alarm_cooldown_ms=args.alarm_cooldown_seconds * 1000,
                min_alarm_confidence=args.alarm_confidence,
                detect_initial_inside=args.detect_initial_inside,
            ),
        )
    except ValueError as exc:
        print(f"跟踪或违规参数错误: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc

    processed_frames = 0
    source_frames = 0
    last_frame_index = -1
    last_video_time_ms = 0.0
    all_events = []
    started_at = time.perf_counter()

    try:
        detector = YoloDetector(
            args.model,
            confidence=args.confidence,
            iou=args.iou,
            image_size=args.image_size,
            device=args.device,
            allowed_class_names=set(args.classes) | {"person"},
        )
        tracker = ClassAwareByteTrackAdapter(tracker_config)
        pipeline = DetectionPipeline(
            detector=detector,
            tracker=tracker,
            roi=roi,
            state_machine=state_machine,
        )
        visualizer = DetectionVisualizer()

        with FileVideoSource(video_path) as source:
            metadata = source.metadata
            writer = _create_writer(
                output_path,
                metadata.fps / args.frame_interval,
                metadata.width,
                metadata.height,
            )
            try:
                while True:
                    packet = source.read()
                    if packet is None:
                        break

                    should_process = source_frames % args.frame_interval == 0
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
                        result.tracks,
                    )
                    annotated = visualizer.draw_roi(annotated, roi)
                    writer.write(annotated)
                    processed_frames += 1
                    all_events.extend(result.events)

                    if processed_frames % 100 == 0:
                        print(
                            f"已处理 {processed_frames} 帧，"
                            f"事件 {len(all_events)} 条",
                            flush=True,
                        )

                    if args.max_frames and processed_frames >= args.max_frames:
                        break
                if processed_frames:
                    all_events.extend(
                        pipeline.finish(
                            frame_index=last_frame_index,
                            video_time_ms=last_video_time_ms,
                        )
                    )
            finally:
                writer.release()
                pipeline.close()
    except (VideoSourceError, DetectorError, TrackerError) as exc:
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
        "roi": roi.to_dict(),
        "processed_frames": processed_frames,
        "source_frames_read": source_frames,
        "elapsed_seconds": round(elapsed_seconds, 3),
        "processing_fps": round(processed_frames / elapsed_seconds, 3),
        "event_count": len(all_events),
        "events": [asdict(event) for event in all_events],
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
    writer = cv2.VideoWriter(
        str(path),
        cv2.VideoWriter_fourcc(*"mp4v"),
        fps if fps > 0 else 25.0,
        (width, height),
    )
    if not writer.isOpened():
        writer.release()
        raise VideoSourceError(f"无法创建输出视频: {path}")
    return writer


if __name__ == "__main__":
    main()

