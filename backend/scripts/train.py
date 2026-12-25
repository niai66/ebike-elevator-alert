import argparse
import json
from pathlib import Path
import shutil
import sys


BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from app.ai.dataset import (  # noqa: E402
    DatasetValidationError,
    prepare_yolo_dataset,
)
from app.ai.detector import DetectorError, resolve_model_reference  # noqa: E402
from app.core.runtime import (  # noqa: E402
    PROJECT_ROOT,
    configure_ml_runtime,
)


def _fraction(value: str) -> float:
    try:
        number = float(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("必须是 0 到 1 之间的小数") from exc
    if not 0.0 <= number <= 1.0:
        raise argparse.ArgumentTypeError("必须是 0 到 1 之间的小数")
    return number


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="训练电梯两轮车 YOLOv8n 检测模型"
    )
    parser.add_argument(
        "--data",
        type=Path,
        default=PROJECT_ROOT / "backend/configs/elevator_dataset.yaml",
        help="数据集 YAML",
    )
    parser.add_argument(
        "--model",
        default="elevator_yolov8n-best.pt",
        help="基础权重名称或本地权重路径",
    )
    parser.add_argument("--epochs", type=int, default=50)
    parser.add_argument("--image-size", type=int, default=640)
    parser.add_argument("--batch", type=int, default=8)
    parser.add_argument("--device", default="0", help="GPU 编号或 cpu")
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--patience", type=int, default=15)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument(
        "--hsv-h",
        type=_fraction,
        default=0.01,
        help="HSV 色相扰动幅度，默认 0.01",
    )
    parser.add_argument(
        "--hsv-s",
        type=_fraction,
        default=0.35,
        help="HSV 饱和度扰动幅度，默认 0.35",
    )
    parser.add_argument(
        "--hsv-v",
        type=_fraction,
        default=0.25,
        help="HSV 明度扰动幅度，默认 0.25",
    )
    parser.add_argument("--name", default="elevator_yolov8n")
    parser.add_argument(
        "--project",
        type=Path,
        default=PROJECT_ROOT / "backend/runs/detect",
    )
    parser.add_argument(
        "--copy-best-to",
        type=Path,
        default=PROJECT_ROOT / "weights/elevator_yolov8n-best.pt",
    )
    parser.add_argument("--cache", action="store_true")
    parser.add_argument("--resume", action="store_true")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    try:
        summary, resolved_data = prepare_yolo_dataset(args.data)
        model_reference = resolve_model_reference(args.model)
    except (DatasetValidationError, DetectorError) as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(2) from exc

    configure_ml_runtime()
    from ultralytics import YOLO

    model = YOLO(model_reference)
    model.train(
        data=str(resolved_data),
        epochs=args.epochs,
        imgsz=args.image_size,
        batch=args.batch,
        device=args.device,
        workers=args.workers,
        patience=args.patience,
        seed=args.seed,
        hsv_h=args.hsv_h,
        hsv_s=args.hsv_s,
        hsv_v=args.hsv_v,
        project=str(args.project),
        name=args.name,
        exist_ok=True,
        cache=args.cache,
        resume=args.resume,
        plots=True,
        verbose=True,
    )

    save_dir = Path(model.trainer.save_dir)
    best_weight = save_dir / "weights/best.pt"
    if best_weight.is_file():
        destination = args.copy_best_to.resolve()
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(best_weight, destination)
        print(f"最佳权重已复制到: {destination}")

    metadata = {
        "dataset": summary.to_dict(),
        "training": {
            **vars(args),
            "data": str(args.data),
            "resolved_data": str(resolved_data),
            "model": model_reference,
            "project": str(args.project),
            "copy_best_to": str(args.copy_best_to),
        },
        "run_dir": str(save_dir),
    }
    metadata_path = (
        PROJECT_ROOT
        / "backend/runtime"
        / f"training-{args.name}.json"
    )
    metadata_path.parent.mkdir(parents=True, exist_ok=True)
    metadata_path.write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2, default=str),
        encoding="utf-8",
    )
    print(f"训练记录已写入: {metadata_path}")


if __name__ == "__main__":
    main()

