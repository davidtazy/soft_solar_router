from abc import ABC, abstractmethod
from dataclasses import dataclass, fields


from datetime import datetime, timedelta
from typing import Optional

from .power import EnergyUnit, PowerUnit

# how far back the last "full" status is searched
LAST_FULL_SEARCH_DAYS = 5


@dataclass
class MonitorData:
    timestamp: datetime
    power_import: Optional[PowerUnit] = None
    instant_solar_production: Optional[PowerUnit] = None
    total_solar_production: Optional[EnergyUnit] = None
    switch_state: Optional[bool] = None
    soft_solar_router_state: Optional[str] = None
    instant_battery_soc: Optional[int] = None
    instant_battery_power: Optional[PowerUnit] = None

    def is_empty(self) -> bool:
        return len(self.to_dict()) <= 1

    def to_dict(self):
        ret = {}
        for field in fields(self):
            self._append_to_dict(ret, field)
        return ret

    def _append_to_dict(self, ret, field):
        value = getattr(self, field.name)
        name = field.name

        if value is None:
            return

        if isinstance(value, datetime):
            value = int(value.timestamp())

        if isinstance(value, PowerUnit):
            value = value.ToWatts()
            name = f"{name}_watt"
        if isinstance(value, EnergyUnit):
            value = value.ToWattsHours()
            name = f"{name}_wh"

        ret[name] = value


class Monitoring(ABC):
    @abstractmethod
    def push(self, measure: MonitorData) -> int:
        pass

    @abstractmethod
    def get_solar_heater_powered_on_duration(self)-> timedelta:
        pass

    @abstractmethod
    def get_solar_heater_powered_on_duration_last_night(self)-> timedelta:
        pass

    @abstractmethod
    def get_solar_heater_powered_on_duration_today(self)-> timedelta:
        pass

    @abstractmethod
    def get_last_time_status_full(self) -> Optional[datetime]:
        """None when not full during the last LAST_FULL_SEARCH_DAYS days"""
        pass
