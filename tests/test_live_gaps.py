"""Leere Meldungen und Verbindungsstatus im Live-Strom (Issue #3).

Am echten MC3.0 (24.12.2026) kamen zwischen den Kochdaten Meldungen mit
``connected=True``, aber leerem ``extraInfo`` und ``hexCommand``. Sie setzten
alle Live-Sensoren auf „unbekannt" („keine verwertbare Quelle").
"""
import datetime as dt
import types
from pathlib import Path

import pytest

from test_live_reconnect import FakeAuth, _load_coordinator

NS = _load_coordinator()
GERAET = "MC30-XYZ"
KOCHT = '{"command":1,"commandType":"RUNNING","speed":2}'


class Uhr:
    jetzt = dt.datetime(2026, 12, 24, 9, 0)


@pytest.fixture
def live(monkeypatch):
    monkeypatch.setitem(NS, "utcnow", lambda: Uhr.jetzt)
    monkeypatch.setattr(Uhr, "jetzt", Uhr.jetzt)
    geraete = NS["McCoordinator"](object(), None, None)
    geraete.data = {"devices": {GERAET: {"iotConnectionStatus": "DISCONNECT"}}}
    geraete.meldungen = 0

    def gemeldet():
        geraete.meldungen += 1

    geraete.async_update_listeners = gemeldet
    c = NS["McLiveCoordinator"](object(), None, FakeAuth(), None, geraete=geraete)
    c.async_update_listeners = lambda: None
    return c


def _meldung(status="CONNECT", extra="", modell="MC3.0", geraet=GERAET):
    return NS["DeviceStatus"](device_id=geraet, device_model=modell,
                              iot_connection_status=status, extra_info=extra)


def test_leere_meldung_loescht_die_werte_nicht(live):
    live._verarbeiten(_meldung(extra=KOCHT))
    live._verarbeiten(_meldung())
    assert live.data.command_type == "running"
    assert len(live.gesetzt) == 1


def test_leere_meldungen_halten_alte_werte_nicht_frisch(live):
    live._verarbeiten(_meldung(extra=KOCHT))
    Uhr.jetzt += NS["LIVE_STALE_AFTER"] + dt.timedelta(seconds=1)
    live._verarbeiten(_meldung())
    assert live.stale


def test_trennung_macht_werte_ungueltig(live):
    live._verarbeiten(_meldung(extra=KOCHT))
    live._verarbeiten(_meldung("DISCONNECT"))
    assert live.stale
    assert not live.device_connected(GERAET)
    Uhr.jetzt += NS["LIVE_RECONNECT_GRACE"] + dt.timedelta(seconds=1)
    live._verarbeiten(_meldung())
    assert live.data is None and live.stale and live.device_connected(GERAET)


def test_kurzer_aussetzer_behaelt_die_werte(live):
    """Am echten Gerät: DISCONNECT und 0,5 s später wieder CONNECT."""
    live._verarbeiten(_meldung(extra=KOCHT))
    live._verarbeiten(_meldung("DISCONNECT"))
    Uhr.jetzt += dt.timedelta(seconds=0.5)
    live._verarbeiten(_meldung())
    assert not live.stale and live.data.command_type == "running"


def test_verbindungsstatus_kommt_sofort_aus_dem_strom(live):
    assert not live.device_connected(GERAET)
    live._verarbeiten(_meldung())
    live._verarbeiten(_meldung())
    assert live.device_connected(GERAET)
    assert live._geraete.meldungen == 1      # nur beim Wechsel


def test_verbindungsstatus_auch_fuer_andere_modelle(live):
    live._geraete.data["devices"]["C1"] = {"iotConnectionStatus": "DISCONNECT"}
    live._verarbeiten(_meldung(modell="MC0.5", geraet="C1", extra=KOCHT))
    assert live.device_connected("C1")
    assert live.data is None                 # Kochdaten weiterhin nur MC3.0


@pytest.mark.parametrize("status,geraet", [("", GERAET), ("CONNECT", "fremd"), ("CONNECT", "")])
def test_unklare_meldung_aendert_nichts(live, status, geraet):
    live._verarbeiten(_meldung(status, geraet=geraet))
    assert not live.device_connected(GERAET)
    assert live._geraete.meldungen == 0


def test_verfuegbarkeit_verbunden_aber_ruhend():
    """Nach einem Neuladen: verbunden, noch keine Daten → „unbekannt"."""
    quelle = (Path(__file__).resolve().parents[1] / "custom_components"
              / "monsieur_cuisine" / "entity.py").read_text(encoding="utf-8")
    quelle = quelle[quelle.index("class McLiveEntity"):]

    class Basis:
        def __class_getitem__(cls, item):
            return cls

        def __init__(self, coordinator):
            self.coordinator = coordinator

    ns = {"CoordinatorEntity": Basis, "McLiveCoordinator": object, "DeviceInfo": dict,
          "DOMAIN": "monsieur_cuisine", "DeviceLiveStatus": object}
    exec(compile("from __future__ import annotations\n" + quelle, "entity.py", "exec"), ns)

    def entitaet(daten, stale, verbunden):
        live = types.SimpleNamespace(data=daten, stale=stale,
                                     device_connected=lambda dev: verbunden)
        return ns["McLiveEntity"](live, GERAET, "cook_state")

    ruht = entitaet(None, True, True)
    assert ruht.available and ruht.status is None
    assert not entitaet(None, True, False).available
    alt = entitaet("ALT", True, True)
    assert alt.available and alt.status is None        # veralteter Wert wird nicht gezeigt
    assert entitaet("NEU", False, False).status == "NEU"
