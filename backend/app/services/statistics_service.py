from collections import Counter
from datetime import datetime, timedelta, timezone

from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.models.alarm import AlarmRecord
from app.models.detection_task import DetectionTask
from app.models.device import Device
from app.models.enums import DetectionTaskStatus, DeviceStatus
from app.models.video_source import VideoSource
from app.schemas.statistics import (
    AlarmStatusCount,
    AlarmStatusData,
    AlarmTrendData,
    DeviceRankingData,
    DeviceRankingItem,
    StatisticsOverview,
    TrendPoint,
)
from app.utils.time import (
    CHINA_TIMEZONE,
    china_day_start_utc,
    china_month_start_utc,
    china_now,
)


def get_overview(db: Session) -> StatisticsOverview:
    today_start = china_day_start_utc()
    week_start = china_day_start_utc(days_ago=china_now().weekday())
    month_start = china_month_start_utc()

    def alarm_count(start: datetime | None = None) -> int:
        query = select(func.count()).select_from(AlarmRecord)
        if start is not None:
            query = query.where(AlarmRecord.alarm_time >= start)
        return int(db.scalar(query) or 0)

    return StatisticsOverview(
        today_alarm_count=alarm_count(today_start),
        week_alarm_count=alarm_count(week_start),
        month_alarm_count=alarm_count(month_start),
        total_alarm_count=alarm_count(),
        online_device_count=int(
            db.scalar(
                select(func.count())
                .select_from(Device)
                .where(Device.status == DeviceStatus.ONLINE)
            )
            or 0
        ),
        running_task_count=int(
            db.scalar(
                select(func.count())
                .select_from(DetectionTask)
                .where(DetectionTask.status == DetectionTaskStatus.RUNNING)
            )
            or 0
        ),
    )


def get_alarm_trend(db: Session, *, days: int) -> AlarmTrendData:
    start = china_day_start_utc(days_ago=days - 1)
    times = db.scalars(
        select(AlarmRecord.alarm_time).where(AlarmRecord.alarm_time >= start)
    )
    counts = Counter(
        value.replace(tzinfo=timezone.utc)
        .astimezone(CHINA_TIMEZONE)
        .date()
        .isoformat()
        for value in times
    )
    today = china_now().date()
    items = []
    for offset in range(days - 1, -1, -1):
        date_value = (today - timedelta(days=offset)).isoformat()
        items.append(
            TrendPoint(date=date_value, count=int(counts.get(date_value, 0)))
        )
    return AlarmTrendData(items=items)


def get_device_ranking(
    db: Session,
    *,
    limit: int,
) -> DeviceRankingData:
    alarm_count = func.count(AlarmRecord.id)
    rows = db.execute(
        select(
            Device.id,
            func.coalesce(Device.name, VideoSource.name).label("display_name"),
            alarm_count.label("alarm_count"),
        )
        .select_from(AlarmRecord)
        .join(VideoSource, VideoSource.id == AlarmRecord.source_id)
        .outerjoin(Device, Device.id == VideoSource.device_id)
        .group_by(Device.id, Device.name, VideoSource.name)
        .order_by(desc(alarm_count))
        .limit(limit)
    )
    return DeviceRankingData(
        items=[
            DeviceRankingItem(
                device_id=row.id,
                device_name=row.display_name,
                alarm_count=int(row.alarm_count),
            )
            for row in rows
        ]
    )


def get_alarm_status_distribution(db: Session) -> AlarmStatusData:
    rows = db.execute(
        select(
            AlarmRecord.status,
            func.count(AlarmRecord.id),
        ).group_by(AlarmRecord.status)
    )
    return AlarmStatusData(
        items=[
            AlarmStatusCount(status=row[0], count=int(row[1]))
            for row in rows
        ]
    )

