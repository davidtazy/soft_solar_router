"""Vérifie le relevé des mesures, avec le vrai lecteur du compteur solaire.

Le compteur solaire répond par un faux réseau ; la batterie et l'historique sont factices.
"""

from datetime import datetime, time
from unittest.mock import MagicMock

import pytest
from freezegun import freeze_time

import soft_solar_router.application.__main__ as main_loop
from soft_solar_router.application.interfaces.battery import BatteryData
from soft_solar_router.application.interfaces.power import PowerUnit
from soft_solar_router.power import envoy

NOW = datetime(2026, 12, 21, 12)


class FakeEnvoyNetwork:
    """Réponses de l'Envoy : 500 W d'import réseau et 1200 W de production."""

    def __init__(self):
        self.status_code = 200

    def get(self, url, **kwargs):
        response = MagicMock(status_code=self.status_code)
        if self.status_code != 200:
            response.raise_for_status.side_effect = envoy.requests.HTTPError(
                f"{self.status_code} Client Error: Unauthorized for url: {url}"
            )
        if url.endswith("/ivp/meters/readings"):
            response.json.return_value = [{"activePower": 1200}, {"activePower": 500}]
        else:
            response.json.return_value = {
                "production": {"pcu": {"wattHoursToday": 3000}}
            }
        return response


@pytest.fixture
def network(monkeypatch):
    network = FakeEnvoyNetwork()
    monkeypatch.setattr(envoy.requests, "get", network.get)
    return network


@pytest.fixture
def battery():
    battery = MagicMock()
    battery.update.return_value = BatteryData(
        timestamp=NOW,
        soc_percent=60,
        instant_power=PowerUnit.FromWatts(-300),
        state="Discharging",
    )
    return battery


@pytest.fixture
def history(monkeypatch, network, battery):
    history = MagicMock()
    for name, value in {
        "power": envoy.Envoy(host="envoy", token="jeton", max_duration=time(minute=15)),
        "battery": battery,
        "monitoring": history,
    }.items():
        monkeypatch.setattr(main_loop, name, value)
    return history


def measure(history) -> dict:
    """Relève les mesures et renvoie celles que l'historique a reçues."""
    with freeze_time(NOW):
        main_loop.update_power()
        assert history.push.call_count == 1
        return history.push.call_args.args[0].to_dict()


def test_mesures_1_compteur_et_batterie_enregistres(history):
    measures = measure(history)
    assert measures["power_import_watt"] == 500
    assert measures["instant_solar_production_watt"] == 1200
    assert measures["instant_battery_soc"] == 60
    assert measures["instant_battery_power_watt"] == -300


def test_mesures_2_batterie_enregistree_malgre_un_jeton_expire(history, network, battery, caplog):
    # Étant donné un compteur solaire qui refuse l'accès
    network.status_code = 401
    # Et une batterie à 60 % qui fournit 300 W (une décharge est négative)
    assert battery.update.return_value.soc_percent == 60
    assert battery.update.return_value.instant_power == PowerUnit.FromWatts(-300)

    # Quand le routeur relève les mesures
    measures = measure(history)

    # Alors l'historique reçoit le niveau et la puissance de la batterie
    assert measures["instant_battery_soc"] == 60
    assert measures["instant_battery_power_watt"] == -300
    # Et il ne reçoit aucune mesure du compteur solaire
    assert "power_import_watt" not in measures
    assert "instant_solar_production_watt" not in measures
    assert "total_solar_production_wh" not in measures
    # Et la panne du compteur solaire est notée dans le journal
    assert "401 Client Error: Unauthorized" in caplog.text
