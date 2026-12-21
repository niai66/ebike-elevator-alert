import os
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[3]
BACKEND_ROOT = PROJECT_ROOT / "backend"
RUNTIME_ROOT = BACKEND_ROOT / "runtime"
CACHE_ROOT = BACKEND_ROOT / ".cache"
ULTRALYTICS_CONFIG_DIR = BACKEND_ROOT / ".ultralytics"


def project_path(value: str | Path) -> Path:
    path = Path(value).expanduser()
    return path if path.is_absolute() else PROJECT_ROOT / path


def configure_ml_runtime() -> None:
    """Keep Ultralytics, PyTorch and Matplotlib caches inside the project."""
    cache_directories = {
        "YOLO_CONFIG_DIR": ULTRALYTICS_CONFIG_DIR,
        "MPLCONFIGDIR": CACHE_ROOT / "matplotlib",
        "TORCH_HOME": CACHE_ROOT / "torch",
    }
    for variable, directory in cache_directories.items():
        directory.mkdir(parents=True, exist_ok=True)
        os.environ.setdefault(variable, str(directory))

    RUNTIME_ROOT.mkdir(parents=True, exist_ok=True)

