from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import Settings, get_settings
from app.db.base import Base
from app.db.session import get_db
from app.main import create_app
from app.models import (  # noqa: F401
    AlarmHandleRecord,
    AlarmRecord,
    DetectionEvent,
    DetectionRecord,
    DetectionTask,
    Device,
    Elevator,
    SystemSetting,
    User,
    VideoSource,
    WorkOrder,
)


@pytest.fixture
def test_settings() -> Settings:
    return Settings(
        environment="testing",
        log_level="WARNING",
        jwt_secret=SecretStr("testing-secret-key-with-sufficient-length"),
    )


@pytest.fixture
def db_session() -> Generator[Session, None, None]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )
    with session_factory() as session:
        yield session
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def client(
    db_session: Session,
    test_settings: Settings,
) -> Generator[TestClient, None, None]:
    application = create_app(test_settings)

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    application.dependency_overrides[get_db] = override_get_db
    application.dependency_overrides[get_settings] = lambda: test_settings
    with TestClient(application) as test_client:
        yield test_client
    application.dependency_overrides.clear()

