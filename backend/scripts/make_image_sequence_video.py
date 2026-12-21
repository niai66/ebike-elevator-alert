import argparse
from pathlib import Path

import cv2


IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="将图片序列转换为本地测试视频，不用于模型精度评估"
    )
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--fps", type=float, default=2.0)
    parser.add_argument("--limit", type=int)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    input_directory = args.input.expanduser().resolve()
    output_path = args.output.expanduser().resolve()
    if not input_directory.is_dir():
        raise SystemExit(f"图片目录不存在: {input_directory}")
    if args.fps <= 0:
        raise SystemExit("--fps 必须大于 0")

    image_paths = sorted(
        path
        for path in input_directory.iterdir()
        if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS
    )
    if args.limit:
        image_paths = image_paths[: args.limit]
    if not image_paths:
        raise SystemExit("输入目录中没有可用图片")

    first_frame = cv2.imread(str(image_paths[0]))
    if first_frame is None:
        raise SystemExit(f"无法读取图片: {image_paths[0]}")
    height, width = first_frame.shape[:2]

    output_path.parent.mkdir(parents=True, exist_ok=True)
    writer = cv2.VideoWriter(
        str(output_path),
        cv2.VideoWriter_fourcc(*"mp4v"),
        args.fps,
        (width, height),
    )
    if not writer.isOpened():
        writer.release()
        raise SystemExit(f"无法创建输出视频: {output_path}")

    written = 0
    try:
        for image_path in image_paths:
            frame = cv2.imread(str(image_path))
            if frame is None:
                print(f"跳过无法读取的图片: {image_path}")
                continue
            if frame.shape[:2] != (height, width):
                frame = cv2.resize(frame, (width, height))
            writer.write(frame)
            written += 1
    finally:
        writer.release()

    print(f"已写入 {written} 帧: {output_path}")


if __name__ == "__main__":
    main()

