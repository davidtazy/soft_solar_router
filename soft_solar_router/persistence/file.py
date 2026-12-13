from datetime import datetime, timedelta
import os
from soft_solar_router.application.interfaces.persistence import Persistence

class FilePersistence(Persistence):
    def __init__(self, file_path: str, night_end_hour: int = 2):
        """night_end_hour: hour when the night heating ends; a later request is for the next night"""
        self.file_path = file_path
        self._night_end = timedelta(hours=night_end_hour)
        self._cached_date = None
        self._load()

    def _get_adjusted_today(self,now: datetime) -> str:
        # The day changes when the night heating ends, not at midnight
        adjusted_now = now - self._night_end
        return adjusted_now.strftime("%Y-%m-%d")

    def _load(self):
        if os.path.exists(self.file_path):
            with open(self.file_path, "r") as f:
                self._cached_date = f.read().strip()

    def _save(self):
        with open(self.file_path, "w") as f:
            f.write(self._cached_date)

    def is_waterheater_on_manually_requested_today(self, now: datetime) -> bool:
        return self._cached_date == self._get_adjusted_today(now)

    def set_manual_request(self, now: datetime, enabled: bool):
        if enabled:
            self._cached_date = self._get_adjusted_today(now)
        else:
            self._cached_date = ""
        self._save()
