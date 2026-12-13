"""Vérifie le dernier plein affiché par la page, avec le vrai lecteur d'historique.

La base InfluxDB est factice : elle ne prouve pas que la requête est valide pour InfluxDB.
"""

from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from soft_solar_router.application.immediate_heating import ImmediateHeating
from soft_solar_router.application.interfaces.settings import Settings
from soft_solar_router.application.state_machine import SolarRouterStateMachine
from soft_solar_router.monitoring import influx
from soft_solar_router.webview.router import create_router


class FakeDatabase:
    """Base factice : renvoie l'état le plus récent parmi ceux que la requête demande."""

    def __init__(self):
        self.last_time_by_state = {}

    def query(self, query: str):
        times = [
            last_time
            for state, last_time in self.last_time_by_state.items()
            if f'"{state}"' in query
        ]
        if not times:
            return []
        record = MagicMock()
        record.get_time.return_value = max(times)
        record.get_value.return_value = 0
        return [MagicMock(records=[record])]


@pytest.fixture
def database():
    return FakeDatabase()


@pytest.fixture
def client(monkeypatch, database):
    monkeypatch.setattr(influx.influxdb_client, "InfluxDBClient", MagicMock())
    history = influx.Influx("url", "org", "token")
    history.query_api = database

    weather = MagicMock()
    weather.forecast.return_value = []
    persistence = MagicMock()
    persistence.is_waterheater_on_manually_requested_today.return_value = False

    app = FastAPI()
    immediate_heating = ImmediateHeating(timedelta(hours=4))
    app.include_router(
        create_router(weather, Settings(), history, persistence, immediate_heating)
    )
    return TestClient(app)


def hours_ago(hours: int) -> datetime:
    return datetime.now(timezone.utc) - timedelta(hours=hours)


def test_plein_1_pendant_la_chauffe_de_jour(client, database):
    day_full = SolarRouterStateMachine().full.name
    database.last_time_by_state = {day_full: hours_ago(3)}

    response = client.get("/")

    assert "Dernier Full: <strong>il y a 3 heures</strong>" in response.text


def test_plein_2_pendant_la_chauffe_de_nuit(client, database):
    # aucun plein de jour : la base n'en trouve pas sur les 5 derniers jours
    night_full = SolarRouterStateMachine().forced_full.name
    database.last_time_by_state = {night_full: hours_ago(8)}

    response = client.get("/")

    assert "Dernier Full: <strong>il y a 8 heures</strong>" in response.text
