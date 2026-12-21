import argparse
import json
from pathlib import Path
import sys


BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from app.ai.dataset import (  # noqa: E402
    DatasetValidationError,
    load_yolo_dataset,
)
from app.core.runtime import PROJECT_ROOT  # noqa: E402


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="校验 YOLO 数据集")
    parser.add_argument(
        "--data",
        type=Path,
        default=PROJECT_ROOT / "backend/configs/elevator_dataset.yaml",
        help="数据集 YAML 路径",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    try:
        summary = load_yolo_dataset(args.data)
    except DatasetValidationError as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(2) from exc

    print(
        json.dumps(
            summary.to_dict(),
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()

