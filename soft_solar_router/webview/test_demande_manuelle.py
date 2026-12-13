"""Vérifie la demande manuelle de bout en bout : page web, enregistrement, boucle principale.

Seuls le matériel et les services extérieurs sont factices.
"""

import re
from datetime import datetime, time, timedelta, timezone
from unittest.mock import MagicMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from freezegun import freeze_time

import soft_solar_router.application.__main__ as main_loop
from soft_solar_router.application.events import get_forced_period_end_hour
from soft_solar_router.application.immediate_heating import ImmediateHeating
from soft_solar_router.application.interfaces.settings import Settings
from soft_solar_router.application.interfaces.weather import WeatherData
from soft_solar_router.application.state_machine import SolarRouterStateMachine
from soft_solar_router.monitoring import influx
from soft_solar_router.persistence.file import FilePersistence
from soft_solar_router.switch.fake import FakeSwitch
from soft_solar_router.webview.router import create_router


class Router:
    """Routeur solaire dont on choisit l'heure, avec une météo toujours ensoleillée."""

    def __init__(self, monkeypatch, db_path):
        self._monkeypatch = monkeypatch
        self._db_path = db_path
        self.is_red_day = False
        self.power_samples = lambda now: []
        self.last_time_full = lambda: datetime.now(timezone.utc) - timedelta(days=1)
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
            too_much_import_duration=time(minute=1),
            too_much_import_watts=1000,
            no_import_duration=time(minute=5),
            no_import_watts=300,
            is_enough_sun_duration=time(minute=1),
            is_enough_sun_minimal_watts=1100,
            immediate_max_duration=timedelta(hours=4),
        )

        weather = MagicMock()
        weather.forecast.return_value = [
            WeatherData(datetime(2026, 6, 10) + timedelta(hours=hour), 800)
            for hour in range(24 * 4)
        ]

        grid = MagicMock()
        grid.is_red_today.side_effect = lambda now: self.is_red_day
        grid.is_red_tomorrow.return_value = False

        power = MagicMock()
        power.get.side_effect = lambda now: self.power_samples(now)
        battery = MagicMock()
        battery.get.return_value = []

        monitoring = MagicMock()
        monitoring.get_solar_heater_powered_on_duration_last_night.return_value = (
            timedelta()
        )
        monitoring.get_solar_heater_powered_on_duration_today.return_value = timedelta()
        monitoring.get_last_time_status_full.side_effect = (
            lambda: self.last_time_full()
        )

        persistence = FilePersistence(
            self._db_path, night_end_hour=get_forced_period_end_hour(settings)
        )
        immediate_heating = ImmediateHeating(settings.immediate_max_duration)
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
            "immediate_heating": immediate_heating,
            "switch": self._switch,
            "ntf": MagicMock(),
        }.items():
            self._monkeypatch.setattr(main_loop, name, value)

        app = FastAPI()
        app.include_router(
            create_router(
                weather, settings, monitoring, persistence, immediate_heating
            )
        )
        self._client = TestClient(app)

    def is_heating_at(self, now: datetime) -> bool:
        """Exécute la boucle principale à cette heure et lit l'interrupteur."""
        with freeze_time(now):
            main_loop.update_sm()
        # sinon la boucle a échoué avant de commander l'interrupteur
        assert self._switch.history()[-1].timestamp == now
        return self._switch.state

    def request(self, now: datetime, enabled: bool) -> bool:
        """Actionne le bouton de la page et renvoie l'état que la page affiche ensuite."""
        with freeze_time(now):
            # une case décochée n'est pas envoyée par le navigateur
            data = {"force_state": "true"} if enabled else {}
            response = self._client.post("/force", data=data)
        return self._is_request_shown(response)

    def request_immediate(self, now: datetime, enabled: bool) -> bool:
        """Actionne « Chauffer l'eau maintenant » et renvoie l'état affiché ensuite."""
        with freeze_time(now):
            data = {"immediate_state": "true"} if enabled else {}
            response = self._client.post("/immediate", data=data)
        return self._is_checked(response, "immediateSwitch")

    def shows_immediate_at(self, now: datetime) -> bool:
        """Ouvre la page à cette heure et lit l'état de la chauffe immédiate."""
        return self._is_checked(self.open_page(now), "immediateSwitch")

    def open_page(self, now: datetime):
        """Ouvre la page à cette heure."""
        with freeze_time(now):
            return self._client.get("/")

    def shows_request_at(self, now: datetime) -> bool:
        """Ouvre la page à cette heure et lit l'état du bouton."""
        return self._is_request_shown(self.open_page(now))

    def _is_request_shown(self, response) -> bool:
        return self._is_checked(response, "forceSwitch")

    @staticmethod
    def _is_checked(response, switch_id: str) -> bool:
        assert response.status_code == 200
        switch = re.search(rf'<input[^>]*id="{switch_id}"[^>]*>', response.text)
        assert switch is not None
        return "checked" in switch.group()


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


def test_demande_5_demande_a_4_h_compte_pour_le_soir_qui_vient(router):
    assert router.request(datetime(2026, 6, 11, 4), enabled=True) is True

    assert router.is_heating_at(datetime(2026, 6, 11, 4, 1)) is False
    assert router.shows_request_at(datetime(2026, 6, 11, 12)) is True
    assert router.shows_request_at(datetime(2026, 6, 11, 21, 59)) is True
    assert router.is_heating_at(datetime(2026, 6, 11, 22)) is True


def test_demande_6_page_utilisable_sans_plein_depuis_5_jours(router, monkeypatch):
    # le vrai lecteur d'historique, face à une base qui ne trouve aucun « Plein »
    monkeypatch.setattr(influx.influxdb_client, "InfluxDBClient", MagicMock())
    history = influx.Influx("url", "org", "token")
    history.query_api.query.return_value = []
    router.last_time_full = history.get_last_time_status_full

    response = router.open_page(datetime(2026, 6, 10, 15))

    assert response.status_code == 200
    assert "Dernier Full: <strong>il y a plus de 5 jours</strong>" in response.text
    assert router.request(datetime(2026, 6, 10, 15), enabled=True) is True
