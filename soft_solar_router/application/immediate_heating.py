from datetime import datetime, timedelta
from typing import Optional


class ImmediateHeating:
    """Immediate heating asked by the user. Not saved: a restart cancels it."""

    def __init__(self, max_duration: timedelta):
        """max_duration: heating stops after this delay, even if the water heater is not full"""
        self._max_duration = max_duration
        self._started_at: Optional[datetime] = None

    def start(self, now: datetime) -> None:
        self._started_at = now

    def stop(self) -> None:
        self._started_at = None

    def end_at(self, now: datetime) -> Optional[datetime]:
        """latest end of the immediate heating, None when there is none in progress"""
        started_at = self._started_at
        if started_at is None:
            return None
        end = started_at + self._max_duration
        return end if now < end else None

    def is_active(self, now: datetime) -> bool:
        return self.end_at(now) is not None
