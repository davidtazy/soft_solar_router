"""Vérifie la chauffe immédiate de bout en bout, du bouton de la page à l'interrupteur.

Seuls le matériel et les services extérieurs sont factices.
"""

from datetime import datetime, timedelta

import pytest

from soft_solar_router.application.interfaces.power import (
    EnergyUnit,
    PowerData,
    PowerUnit,
)
from soft_solar_router.webview.test_demande_manuelle import Router


def at(hour: int, minute: int = 0) -> datetime:
    return datetime(2026, 6, 10, hour, minute)


def import_samples(watts_at):
    """Mesures des 15 dernières minutes, une par minute, sans soleil ni batterie."""

    def samples(now: datetime):
        times = [now - timedelta(minutes=minutes) for minutes in range(15, -1, -1)]
        return [
            PowerData(
                timestamp=sample_time,
                # 1 W d'écart d'une mesure à l'autre : une vraie mesure n'est jamais constante
                imported_from_grid=PowerUnit.FromWatts(
                    watts_at(sample_time) + sample_time.minute % 2
                ),
                instant_solar_production=PowerUnit.FromWatts(0),
                total_solar_production=EnergyUnit.FromWattHours(0),
            )
            for sample_time in times
        ]

    return samples


def heating_minutes(router, begin: datetime, end: datetime):
    """Fait tourner le routeur chaque minute et renvoie l'état de l'interrupteur à chaque fois."""
    count = int((end - begin) / timedelta(minutes=1)) + 1
    return [router.is_heating_at(begin + timedelta(minutes=i)) for i in range(count)]


@pytest.fixture
def router(monkeypatch, tmp_path):
    router = Router(monkeypatch, str(tmp_path / "db.json"))
    router.power_samples = import_samples(lambda now: 2300)
    return router


def test_immediate_1_demarre_le_matin(router):
    assert router.is_heating_at(at(6, 29)) is False
    assert router.shows_immediate_at(at(6, 29)) is False

    assert router.request_immediate(at(6, 30), enabled=True) is True

    assert router.is_heating_at(at(6, 31)) is True
    assert router.shows_immediate_at(at(6, 31)) is True


def test_immediate_2_continue_un_jour_rouge_avec_un_import_fort(router):
    router.is_red_day = True
    router.power_samples = import_samples(lambda now: 3000)

    router.request_immediate(at(12), enabled=True)

    assert all(heating_minutes(router, at(12, 1), at(12, 11)))


def test_immediate_3_s_arrete_quand_le_chauffe_eau_est_plein(router):
    # le chauffe-eau ne consomme plus rien à partir de 7 h 45 : il est plein à 8 h
    router.power_samples = import_samples(
        lambda now: 2300 if now < at(7, 45) else 300
    )
    router.request_immediate(at(6, 30), enabled=True)

    assert all(heating_minutes(router, at(6, 31), at(7, 59)))
    assert router.is_heating_at(at(8)) is False
    assert router.shows_immediate_at(at(8)) is False

    # le pilotage habituel reprend : éteint le matin, puis chauffe de jour à 11 h 30
    assert not any(heating_minutes(router, at(8, 1), at(11, 30)))
    assert router.is_heating_at(at(11, 31)) is True


def test_immediate_4_s_arrete_a_la_duree_maximale(router):
    router.request_immediate(at(6, 30), enabled=True)

    assert all(heating_minutes(router, at(6, 31), at(10, 29)))
    assert router.shows_immediate_at(at(10, 29)) is True

    assert router.is_heating_at(at(10, 30)) is False
    assert router.shows_immediate_at(at(10, 30)) is False


def test_immediate_5_s_arrete_a_la_demande(router):
    router.request_immediate(at(6, 30), enabled=True)
    assert router.is_heating_at(at(6, 59)) is True

    assert router.request_immediate(at(7), enabled=False) is False

    assert router.is_heating_at(at(7, 1)) is False
    assert router.shows_immediate_at(at(7, 1)) is False
