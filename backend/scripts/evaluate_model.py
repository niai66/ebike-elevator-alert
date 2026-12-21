import argparse
import json
from pathlib import Path
import sys
from typing import Any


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


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="评估 YOLO 模型")
    parser.add_argument(
        "--weights",
        default="weights/elevator_yolov8n-best.pt",
    )
    parser.add_argument(
        "--data",
        type=Path,
        default=PROJECT_ROOT / "backend/configs/elevator_dataset.yaml",
    )
    parser.add_argument("--split", choices=("val", "test"), default="test")
    parser.add_argument("--image-size", type=int, default=640)
    parser.add_argument("--batch", type=int, default=8)
    parser.add_argument("--device", default="0")
    parser.add_argument("--conf", type=float, default=0.001)
    parser.add_argument("--iou", type=float, default=0.60)
    parser.add_argument("--name", default="elevator_yolov8n_eval")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    try:
        summary, resolved_data = prepare_yolo_dataset(args.data)
        weights = resolve_model_reference(args.weights)
    except (DatasetValidationError, DetectorError) as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(2) from exc

    configure_ml_runtime()
    from ultralytics import YOLO

    model = YOLO(weights)
    metrics = model.val(
        data=str(resolved_data),
        split=args.split,
        imgsz=args.image_size,
        batch=args.batch,
        device=args.device,
        conf=args.conf,
        iou=args.iou,
        project=str(PROJECT_ROOT / "backend/runs/val"),
        name=args.name,
        exist_ok=True,
        plots=True,
        verbose=True,
    )
    payload: dict[str, Any] = {
        "weights": weights,
        "dataset": summary.to_dict(),
        "split": args.split,
        "metrics": _json_safe(metrics.results_dict),
        "save_dir": str(metrics.save_dir),
    }
    output_path = (
        PROJECT_ROOT
        / "backend/runtime"
        / f"evaluation-{args.name}-{args.split}.json"
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    print(f"评估结果已写入: {output_path}")


def _json_safe(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    if hasattr(value, "tolist"):
        return _json_safe(value.tolist())
    if hasattr(value, "item"):
        return value.item()
    return value


if __name__ == "__main__":
    main()

