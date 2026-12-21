from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.common import ApiResponse
from app.schemas.statistics import (
    AlarmStatusData,
    AlarmTrendData,
    DeviceRankingData,
    StatisticsOverview,
)
from app.services import statistics_service


router = APIRouter(prefix="/statistics", tags=["Statistics"])


@router.get("/overview", response_model=ApiResponse[StatisticsOverview])
def get_overview(
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
) -> ApiResponse[StatisticsOverview]:
    return ApiResponse(data=statistics_service.get_overview(db))


@router.get("/alarm-trend", response_model=ApiResponse[AlarmTrendData])
def get_alarm_trend(
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
    days: int = Query(default=7, ge=1, le=90),
) -> ApiResponse[AlarmTrendData]:
    return ApiResponse(data=statistics_service.get_alarm_trend(db, days=days))


@router.get("/device-ranking", response_model=ApiResponse[DeviceRankingData])
def get_device_ranking(
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
    limit: int = Query(default=10, ge=1, le=50),
) -> ApiResponse[DeviceRankingData]:
    return ApiResponse(
        data=statistics_service.get_device_ranking(db, limit=limit)
    )


@router.get("/alarm-status", response_model=ApiResponse[AlarmStatusData])
def get_alarm_status(
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
) -> ApiResponse[AlarmStatusData]:
    return ApiResponse(data=statistics_service.get_alarm_status_distribution(db))

