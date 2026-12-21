from fastapi import APIRouter, Request

from app.core.config import Settings
from app.schemas.common import ApiResponse
from app.schemas.health import HealthData


router = APIRouter(prefix="/health", tags=["Health"])


@router.get("", response_model=ApiResponse[HealthData])
def health_check(request: Request) -> ApiResponse[HealthData]:
    settings: Settings = request.app.state.settings
    return ApiResponse(
        data=HealthData(
            status="ok",
            app_name=settings.app_name,
            version=settings.app_version,
            environment=settings.environment,
        )
    )

