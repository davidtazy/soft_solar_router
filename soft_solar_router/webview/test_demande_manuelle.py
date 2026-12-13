"""Vérifie la demande manuelle de bout en bout : page web, enregistrement, boucle principale.

Seuls le matériel et les services extérieurs sont factices.
"""

from datetime import datetime, time, timedelta, timezone
from unittest.mock import MagicMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from freezegun import freeze_time

import soft_solar_router.application.__main__ as main_loop
from soft_solar_router.application.interfaces.settings import Settings
from soft_solar_router.application.interfaces.weather import WeatherData
from soft_solar_router.application.state_machine import SolarRouterStateMachine
from soft_solar_router.persistence.file import FilePersistence
from soft_solar_router.switch.fake import FakeSwitch
from soft_solar_router.webview.router import create_router


class Router:
    """Routeur solaire dont on choisit l'heure, avec une météo toujours ensoleillée."""

    def __init__(self, monkeypatch, db_path):
        self._monkeypatch = monkeypatch
        self._db_path = db_path
        self.start()

    def start(self):
        """Démarre ou redémarre le routeur : seul le fichier enregistré est conservé."""
        settings = Settings(
            minimal_solar_irradiance_wm2=330,
            forced_hour_begin=22,
            forced_hour_duration=4,
            minimal_daily_solar_hours=4,
            solar_time_begin=time(hour=11, minute=30),
            solar_time_end=time(hour=16, minute=30),
            no_production_when_switch_on=timedelta(minutes=3),
            water_heater_consumption_watts=2000,
        )

        weather = MagicMock()
        weather.forecast.return_value = [
            WeatherData(datetime(2026, 6, 10) + timedelta(hours=hour), 800)
            for hour in range(24 * 4)
        ]

        grid = MagicMock()
        grid.is_red_today.return_value = False
        grid.is_red_tomorrow.return_value = False

        power = MagicMock()
        power.get.return_value = []
        battery = MagicMock()
        battery.get.return_value = []

        monitoring = MagicMock()
        monitoring.get_solar_heater_powered_on_duration_last_night.return_value = (
            timedelta()
        )
        monitoring.get_solar_heater_powered_on_duration_today.return_value = timedelta()
        monitoring.get_last_time_status_full.side_effect = lambda: datetime.now(
            timezone.utc
        ) - timedelta(days=1)

        persistence = FilePersistence(self._db_path)
        self._switch = FakeSwitch(history_duration=timedelta(minutes=4))

        for name, value in {
            "settings": settings,
            "sm": SolarRouterStateMachine(),
            "weather": weather,
            "grid": grid,
            "power": power,
            "battery": battery,
            "monitoring": monitoring,
            "persistence": persistence,
            "switch": self._switch,
            "ntf": MagicMock(),
        }.items():
            self._monkeypatch.setattr(main_loop, name, value)

        app = FastAPI()
        app.include_router(create_router(weather, settings, monitoring, persistence))
        self._client = TestClient(app)

    def is_heating_at(self, now: datetime) -> bool:
        """Exécute la boucle principale à cette heure et lit l'interrupteur."""
        with freeze_time(now):
            main_loop.update_sm()
        # None : la boucle a échoué avant de commander l'interrupteur
        assert self._switch.state is not None
        return self._switch.state

    def request(self, now: datetime, enabled: bool) -> bool:
        """Actionne le bouton de la page et renvoie l'état que la page affiche ensuite."""
        with freeze_time(now):
            # une case décochée n'est pas envoyée par le navigateur
            data = {"force_state": "true"} if enabled else {}
            response = self._client.post("/force", data=data)
        assert response.status_code == 200
        assert 'id="forceSwitch"' in response.text
        return "checked>" in response.text


@pytest.fixture
def router(monkeypatch, tmp_path):
    return Router(monkeypatch, str(tmp_path / "db.json"))


def test_demande_1_chauffe_de_nuit_apres_une_demande_l_apres_midi(router):
    assert router.request(datetime(2026, 6, 10, 15), enabled=True) is True

    assert router.is_heating_at(datetime(2026, 6, 10, 20)) is False
    assert router.is_heating_at(datetime(2026, 6, 10, 21, 59)) is False
    assert router.is_heating_at(datetime(2026, 6, 10, 22)) is True
    assert router.is_heating_at(datetime(2026, 6, 11, 1, 59)) is True
    assert router.is_heating_at(datetime(2026, 6, 11, 2)) is False


def test_demande_2_annulation_pendant_la_chauffe_de_nuit(router):
    router.request(datetime(2026, 6, 10, 15), enabled=True)
    assert router.is_heating_at(datetime(2026, 6, 10, 22)) is True

    assert router.request(datetime(2026, 6, 10, 23), enabled=False) is False

    assert router.is_heating_at(datetime(2026, 6, 10, 23, 1)) is False


def test_demande_3_ne_vaut_que_pour_une_nuit(router):
    router.request(datetime(2026, 6, 10, 15), enabled=True)
    assert router.is_heating_at(datetime(2026, 6, 10, 22)) is True
    assert router.is_heating_at(datetime(2026, 6, 11, 2)) is False

    assert router.is_heating_at(datetime(2026, 6, 11, 22)) is False


def test_demande_4_survit_a_un_redemarrage(router):
    router.request(datetime(2026, 6, 10, 15), enabled=True)

    router.start()

    assert router.is_heating_at(datetime(2026, 6, 10, 22)) is True
