from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.api.websocket import router as websocket_router
from app.core.config import Settings, get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging
from app.realtime.events import WebSocketEventBus
from app.realtime.frames import FrameRegistry
from app.realtime.notifications import NotificationEventBus
from app.realtime.tickets import StreamTicketStore
from app.services.file_storage import FileStorageService
from app.worker.task_manager import DetectionTaskManager


logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = app.state.settings
    task_manager: DetectionTaskManager = app.state.task_manager
    if settings.environment != "testing":
        recovered = task_manager.recover_interrupted_tasks()
        if recovered:
            logger.warning("已标记 %s 个中断检测任务为失败", recovered)
        try:
            task_manager.warm_up()
        except Exception:
            logger.exception(
                "检测模型预热失败；服务继续启动，首个检测任务将重试加载"
            )
    logger.info(
        "%s started: version=%s environment=%s",
        settings.app_name,
        settings.app_version,
        settings.environment,
    )
    yield
    task_manager.shutdown()
    logger.info("%s stopped", settings.app_name)


def create_app(settings: Settings | None = None) -> FastAPI:
    app_settings = settings or get_settings()
    configure_logging(app_settings.log_level)

    application = FastAPI(
        title=app_settings.app_name,
        version=app_settings.app_version,
        debug=app_settings.debug,
        lifespan=lifespan,
    )
    application.state.settings = app_settings
    frame_registry = FrameRegistry()
    event_bus = WebSocketEventBus()
    notification_bus = NotificationEventBus()
    stream_ticket_store = StreamTicketStore(
        expire_seconds=app_settings.stream_ticket_expire_seconds
    )
    file_storage = FileStorageService(app_settings)
    task_manager = DetectionTaskManager(
        settings=app_settings,
        event_bus=event_bus,
        frame_registry=frame_registry,
    )
    application.state.frame_registry = frame_registry
    application.state.event_bus = event_bus
    application.state.notification_bus = notification_bus
    application.state.stream_ticket_store = stream_ticket_store
    application.state.file_storage = file_storage
    application.state.task_manager = task_manager

    application.add_middleware(
        CORSMiddleware,
        allow_origins=app_settings.cors_origin_list,
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(application)
    application.include_router(api_router, prefix=app_settings.api_prefix)
    application.include_router(websocket_router)
    return application


app = create_app()

