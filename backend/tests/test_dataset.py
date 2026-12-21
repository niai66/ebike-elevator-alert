from pathlib import Path

import pytest
import yaml

from app.ai.dataset import DatasetValidationError, load_yolo_dataset


def create_dataset(root: Path) -> Path:
    for split in ("train", "val", "test"):
        image_directory = root / split / "images"
        label_directory = root / split / "labels"
        image_directory.mkdir(parents=True)
        label_directory.mkdir(parents=True)
        (image_directory / f"{split}-sample.jpg").write_bytes(b"image")
        (label_directory / f"{split}-sample.txt").write_text(
            "1 0.5 0.5 0.25 0.40\n2 0.2 0.2 0.10 0.20\n",
            encoding="utf-8",
        )

    config_path = root / "data.yaml"
    config_path.write_text(
        yaml.safe_dump(
            {
                "path": ".",
                "train": "train/images",
                "val": "val/images",
                "test": "test/images",
                "nc": 3,
                "names": ["bicycle", "motorcycle", "person"],
            },
            allow_unicode=True,
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    return config_path


def test_load_yolo_dataset_summarizes_classes(tmp_path: Path) -> None:
    config_path = create_dataset(tmp_path)

    summary = load_yolo_dataset(config_path)

    assert summary.total_images == 3
    assert summary.total_boxes == 6
    assert summary.class_counts == {
        "bicycle": 0,
        "motorcycle": 3,
        "person": 3,
    }
    assert summary.image_counts == {"train": 1, "val": 1, "test": 1}


def test_load_yolo_dataset_rejects_invalid_coordinates(tmp_path: Path) -> None:
    config_path = create_dataset(tmp_path)
    label_path = tmp_path / "train/labels/train-sample.txt"
    label_path.write_text("1 1.5 0.5 0.2 0.2\n", encoding="utf-8")

    with pytest.raises(DatasetValidationError, match="中心点"):
        load_yolo_dataset(config_path)


def test_load_yolo_dataset_rejects_missing_label(tmp_path: Path) -> None:
    config_path = create_dataset(tmp_path)
    (tmp_path / "test/labels/test-sample.txt").unlink()

    with pytest.raises(DatasetValidationError, match="缺少标签"):
        load_yolo_dataset(config_path)

