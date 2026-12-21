from pydantic import BaseModel


class StatisticsOverview(BaseModel):
    today_alarm_count: int
    week_alarm_count: int
    month_alarm_count: int
    total_alarm_count: int
    online_device_count: int
    running_task_count: int


class TrendPoint(BaseModel):
    date: str
    count: int


class AlarmTrendData(BaseModel):
    items: list[TrendPoint]


class DeviceRankingItem(BaseModel):
    device_id: int | None
    device_name: str
    alarm_count: int


class DeviceRankingData(BaseModel):
    items: list[DeviceRankingItem]


class AlarmStatusCount(BaseModel):
    status: str
    count: int


class AlarmStatusData(BaseModel):
    items: list[AlarmStatusCount]

