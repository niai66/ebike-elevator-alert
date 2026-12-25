from fastapi import APIRouter

from app.api.alarms import router as alarms_router
from app.api.auth import router as auth_router
from app.api.detection import router as detection_router
from app.api.health import router as health_router
from app.api.notifications import router as notifications_router
from app.api.settings import router as settings_router
from app.api.statistics import router as statistics_router
from app.api.users import router as users_router
from app.api.videos import router as videos_router
from app.api.video_stream import router as video_stream_router
from app.api.work_orders import router as work_orders_router


api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(auth_router)
api_router.include_router(notifications_router)
api_router.include_router(users_router)
api_router.include_router(videos_router)
api_router.include_router(detection_router)
api_router.include_router(alarms_router)
api_router.include_router(work_orders_router)
api_router.include_router(settings_router)
api_router.include_router(statistics_router)
api_router.include_router(video_stream_router)

