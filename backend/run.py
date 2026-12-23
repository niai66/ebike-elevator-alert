from pathlib import Path

import uvicorn

from app.core.config import get_settings


BACKEND_DIR = Path(__file__).resolve().parent


def main() -> None:
    settings = get_settings()
    uvicorn.run(
        "app.main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.environment == "development",
        reload_dirs=[str(BACKEND_DIR / "app")],
    )


if __name__ == "__main__":
    main()
