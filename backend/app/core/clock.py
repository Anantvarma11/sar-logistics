"""The only place that reads the current time, so tests can replace it."""

from datetime import UTC, date, datetime
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import Depends

INDIA = ZoneInfo("Asia/Kolkata")


def utc_now() -> datetime:
    return datetime.now(UTC)


def india_date(moment: datetime) -> date:
    return moment.astimezone(INDIA).date()


Now = Annotated[datetime, Depends(utc_now)]
