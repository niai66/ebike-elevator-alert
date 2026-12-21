from datetime import datetime, timedelta, timezone


CHINA_TIMEZONE = timezone(timedelta(hours=8), name="Asia/Shanghai")


def utc_now() -> datetime:
    """Return a naive UTC datetime suitable for MySQL DATETIME columns."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def china_now() -> datetime:
    return datetime.now(CHINA_TIMEZONE)


def to_utc_naive(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value
    return value.astimezone(timezone.utc).replace(tzinfo=None)


def china_day_start_utc(*, days_ago: int = 0) -> datetime:
    local_now = china_now() - timedelta(days=days_ago)
    local_start = local_now.replace(hour=0, minute=0, second=0, microsecond=0)
    return to_utc_naive(local_start)


def china_month_start_utc() -> datetime:
    local_now = china_now()
    local_start = local_now.replace(
        day=1,
        hour=0,
        minute=0,
        second=0,
        microsecond=0,
    )
    return to_utc_naive(local_start)

