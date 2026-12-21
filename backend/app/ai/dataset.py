from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import yaml

from app.core.runtime import PROJECT_ROOT, RUNTIME_ROOT


IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
DATASET_SPLITS = ("train", "val", "test")


class DatasetValidationError(ValueError):
    """Raised when a YOLO dataset is missing files or contains invalid labels."""


@dataclass(slots=True)
class DatasetSummary:
    config_path: str
    dataset_root: str
    class_names: list[str]
    split_paths: dict[str, str]
    image_counts: dict[str, int]
    label_counts: dict[str, int]
    box_counts: dict[str, int]
    class_counts: dict[str, int]
    split_class_counts: dict[str, dict[str, int]]

    @property
    def total_images(self) -> int:
        return sum(self.image_counts.values())

    @property
    def total_boxes(self) -> int:
        return sum(self.box_counts.values())

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["total_images"] = self.total_images
        payload["total_boxes"] = self.total_boxes
        return payload


def load_yolo_dataset(
    config_path: str | Path = PROJECT_ROOT / "backend/configs/elevator_dataset.yaml",
    *,
    strict: bool = True,
) -> DatasetSummary:
    config = Path(config_path).expanduser().resolve()
    if not config.is_file():
        raise DatasetValidationError(f"数据集配置不存在: {config}")

    try:
        raw = yaml.safe_load(config.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise DatasetValidationError(f"数据集 YAML 解析失败: {exc}") from exc

    if not isinstance(raw, dict):
        raise DatasetValidationError("数据集 YAML 顶层必须是对象")

    class_names = _parse_class_names(raw)
    dataset_root = _resolve_dataset_root(config, raw.get("path"))
    if not dataset_root.is_dir():
        raise DatasetValidationError(f"数据集根目录不存在: {dataset_root}")

    split_paths: dict[str, Path] = {}
    for split in DATASET_SPLITS:
        split_value = raw.get(split)
        if not split_value:
            raise DatasetValidationError(f"数据集 YAML 缺少 {split} 路径")
        split_path = Path(str(split_value))
        if not split_path.is_absolute():
            split_path = dataset_root / split_path
        split_path = split_path.resolve()
        if not split_path.is_dir():
            raise DatasetValidationError(
                f"{split} 图片目录不存在: {split_path}"
            )
        split_paths[split] = split_path

    errors: list[str] = []
    image_counts: dict[str, int] = {}
    label_counts: dict[str, int] = {}
    box_counts: dict[str, int] = {}
    class_counts = {name: 0 for name in class_names}
    split_class_counts: dict[str, dict[str, int]] = {}

    for split, image_directory in split_paths.items():
        label_directory = image_directory.parent / "labels"
        if not label_directory.is_dir():
            raise DatasetValidationError(
                f"{split} 标签目录不存在: {label_directory}"
            )

        image_files = sorted(
            path
            for path in image_directory.iterdir()
            if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS
        )
        label_files = sorted(label_directory.glob("*.txt"))
        image_counts[split] = len(image_files)
        label_counts[split] = len(label_files)
        box_counts[split] = 0
        split_class_counts[split] = {name: 0 for name in class_names}

        image_by_stem: dict[str, Path] = {}
        for image_path in image_files:
            if image_path.stem in image_by_stem:
                errors.append(
                    f"{split}: 图片文件名重复 {image_path.stem}"
                )
            image_by_stem[image_path.stem] = image_path

        label_by_stem = {path.stem: path for path in label_files}
        for image_path in image_files:
            if image_path.stem not in label_by_stem:
                errors.append(f"{split}: 图片缺少标签 {image_path.name}")

        for label_path in label_files:
            if label_path.stem not in image_by_stem:
                errors.append(f"{split}: 标签缺少图片 {label_path.name}")
                continue

            for line_number, line in enumerate(
                label_path.read_text(encoding="utf-8").splitlines(),
                start=1,
            ):
                line = line.strip()
                if not line:
                    continue

                try:
                    class_name = _parse_label_line(
                        line,
                        class_names,
                    )
                except ValueError as exc:
                    errors.append(
                        f"{split}/{label_path.name}:{line_number}: {exc}"
                    )
                    continue

                class_counts[class_name] += 1
                split_class_counts[split][class_name] += 1
                box_counts[split] += 1

    for split, count in image_counts.items():
        if count == 0:
            errors.append(f"{split}: 没有图片")

    if errors:
        shown_errors = errors[:50]
        suffix = (
            f"\n其余 {len(errors) - len(shown_errors)} 个错误已省略"
            if len(errors) > len(shown_errors)
            else ""
        )
        raise DatasetValidationError(
            "数据集校验失败:\n" + "\n".join(shown_errors) + suffix
        )

    return DatasetSummary(
        config_path=str(config),
        dataset_root=str(dataset_root),
        class_names=class_names,
        split_paths={split: str(path) for split, path in split_paths.items()},
        image_counts=image_counts,
        label_counts=label_counts,
        box_counts=box_counts,
        class_counts=class_counts,
        split_class_counts=split_class_counts,
    )


def write_resolved_dataset_config(
    summary: DatasetSummary,
    output_path: str | Path | None = None,
) -> Path:
    destination = Path(
        output_path or RUNTIME_ROOT / "elevator_dataset.resolved.yaml"
    ).expanduser().resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "path": summary.dataset_root,
        "train": summary.split_paths["train"],
        "val": summary.split_paths["val"],
        "test": summary.split_paths["test"],
        "nc": len(summary.class_names),
        "names": summary.class_names,
    }
    destination.write_text(
        yaml.safe_dump(payload, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )
    return destination


def prepare_yolo_dataset(
    config_path: str | Path = PROJECT_ROOT / "backend/configs/elevator_dataset.yaml",
) -> tuple[DatasetSummary, Path]:
    summary = load_yolo_dataset(config_path)
    resolved_path = write_resolved_dataset_config(summary)
    return summary, resolved_path


def _parse_class_names(raw: dict[str, Any]) -> list[str]:
    names_value = raw.get("names")
    if isinstance(names_value, dict):
        try:
            names = [
                str(names_value[index])
                for index in range(len(names_value))
            ]
        except KeyError as exc:
            raise DatasetValidationError(
                "names 字典的类别编号必须从 0 连续排列"
            ) from exc
    elif isinstance(names_value, list):
        names = [str(name) for name in names_value]
    else:
        raise DatasetValidationError("数据集 YAML 的 names 必须是列表或字典")

    if not names or len(set(names)) != len(names):
        raise DatasetValidationError("类别名称不能为空或重复")

    declared_count = raw.get("nc")
    if declared_count is not None and int(declared_count) != len(names):
        raise DatasetValidationError(
            f"nc={declared_count} 与 names 数量 {len(names)} 不一致"
        )
    return names


def _resolve_dataset_root(
    config_path: Path,
    path_value: Any,
) -> Path:
    if not path_value:
        return config_path.parent

    root = Path(str(path_value)).expanduser()
    if not root.is_absolute():
        root = config_path.parent / root
    return root.resolve()


def _parse_label_line(line: str, class_names: list[str]) -> str:
    fields = line.split()
    if len(fields) != 5:
        raise ValueError(f"标注应为 5 列，实际为 {len(fields)} 列")

    class_id = int(fields[0])
    if class_id < 0 or class_id >= len(class_names):
        raise ValueError(f"类别编号越界: {class_id}")

    center_x, center_y, width, height = (
        float(value) for value in fields[1:]
    )
    if width <= 0 or height <= 0:
        raise ValueError("标注框宽高必须大于 0")
    if any(value < 0 or value > 1 for value in (center_x, center_y)):
        raise ValueError("标注框中心点必须位于 0 到 1")
    if width > 1 or height > 1:
        raise ValueError("标注框宽高不能大于 1")

    return class_names[class_id]

