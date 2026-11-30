"""Der Einmal-Code darf genau EINMAL eingelöst werden.

Es gibt nur noch den Weg über den Browser-Helfer: ``async_step_user`` zeigt
einen Hinweis, ``async_step_login`` baut den External Step auf und wird später
von der Empfangs-Adresse mit dem ``code`` erneut aufgerufen.

Hintergrund: Den Abschluss-Schritt eines Config-Flows können zwei Treiber
aufrufen – der noch offene Einrichtungsdialog (HA weckt ihn über
EVENT_DATA_ENTRY_FLOW_PROGRESSED) und die Empfangs-Adresse. Lag der Code-Tausch
in diesem Schritt, versuchten ihn beide: einer bekam von Lidl `invalid_grant`,
und der erfolgreiche verlor seinen Eintrag, weil der andere den Flow vorher
abgebrochen hatte. Deshalb liegt die Einlösung jetzt im External Step und hängt
an einem gemeinsamen Task.

Die HA-Module werden gestellt, damit der Test ohne Home Assistant läuft.
"""
import asyncio
import sys
import types
from pathlib import Path

import pytest

COMPONENT = Path(__file__).resolve().parents[1] / "custom_components" / "monsieur_cuisine"


class McAuthError(Exception):
    pass


class AbortFlow(Exception):
    """Wie homeassistant.data_entry_flow.AbortFlow."""

    def __init__(self, reason):
        super().__init__(reason)
        self.reason = reason


class FakeConfigFlow:
    """Minimale Nachbildung der HA-Basisklasse ConfigFlow.

    Bildet auch den Unique-ID-Schutz nach: ein zweiter Eintrag mit derselben
    Unique-ID wird wie in HA mit ``already_configured`` abgewiesen. Nur so
    laesst sich pruefen, dass ein Doppel-Aufruf genau EINEN Eintrag ergibt.
    """

    # Von den Tests zwischen den Durchlaeufen geleert.
    angelegt: list = []

    def __init_subclass__(cls, **kwargs):
        pass

    def async_show_form(self, **kw):
        return {"type": "form", **kw}

    def async_external_step(self, **kw):
        return {"type": "external", **kw}

    def async_external_step_done(self, *, next_step_id):
        return {"type": "external_done", "step_id": next_step_id}

    def async_abort(self, *, reason):
        return {"type": "abort", "reason": reason}

    def async_create_entry(self, *, title, data):
        FakeConfigFlow.angelegt.append(self.unique_id)
        return {"type": "create_entry", "title": title, "data": data}

    async def async_set_unique_id(self, unique_id):
        self.unique_id = unique_id

    def _abort_if_unique_id_configured(self):
        if self.unique_id in FakeConfigFlow.angelegt:
            raise AbortFlow("already_configured")


def _stub(name, **attrs):
    mod = types.ModuleType(name)
    for key, value in attrs.items():
        setattr(mod, key, value)
    sys.modules[name] = mod
    return mod


class Zaehler:
    """Zählt, wie oft der Code eingelöst wurde."""

    def __init__(self):
        self.aufrufe = []
        self.fehler = None
        self.verzoegerung = 0

    async def login_with_code(self, session, code, verifier, *, language):
        self.language = language
        self.aufrufe.append((code, verifier))
        if self.verzoegerung:
            await asyncio.sleep(self.verzoegerung)
        if self.fehler:
            raise self.fehler
        return {"jwt": "JWT", "user": {"id": 42, "displayName": "Georg"},
                "companion_app_id": "APP", "lidl_refresh_token": "RT"}


ZAEHLER = Zaehler()


def _load_config_flow():
    vol = _stub("voluptuous", Schema=lambda *a, **k: None, Required=lambda *a, **k: None, In=lambda values: values)
    _stub("homeassistant")
    _stub("homeassistant.config_entries", ConfigFlow=FakeConfigFlow, ConfigFlowResult=dict,
          ConfigEntry=object)
    _stub("homeassistant.helpers")
    _stub("homeassistant.helpers.aiohttp_client",
          async_get_clientsession=lambda hass: "SESSION")
    _stub("homeassistant.helpers.network",
          NoURLAvailableError=type("NoURLAvailableError", (Exception,), {}),
          get_url=lambda hass, **kw: "https://ha.example")

    const_ns = {}
    exec(compile((COMPONENT / "const.py").read_text(), "const.py", "exec"), const_ns)
    pkg = types.ModuleType("mcpkg")
    pkg.__path__ = []
    sys.modules["mcpkg"] = pkg
    _stub("mcpkg.const", **{k: v for k, v in const_ns.items() if not k.startswith("__")})
    _stub("mcpkg.http", ensure_views=lambda hass: None)
    _stub("mcpkg.auth",
          McAuthError=McAuthError,
          PkcePair=types.SimpleNamespace,
          authorize_url=lambda pkce, **kw: "https://accounts.lidl.com/connect/authorize",
          login_with_code=ZAEHLER.login_with_code,
          new_pkce=lambda: types.SimpleNamespace(
              verifier="VERIFIER", challenge="CHALLENGE", state="S", nonce="N"))

    source = (COMPONENT / "config_flow.py").read_text()
    source = (source.replace("from .const import", "from mcpkg.const import")
                    .replace("from .http import", "from mcpkg.http import")
                    .replace("from .mcbridge.auth import", "from mcpkg.auth import"))
    ns = {}
    exec(compile(source, "config_flow.py", "exec"), ns)
    return ns, const_ns


FLOW_NS, CONST = _load_config_flow()


class FakeHass:
    def __init__(self):
        self.data = {}

    def async_create_task(self, coro):
        return asyncio.ensure_future(coro)


def _neuer_flow():
    flow = FLOW_NS["McConfigFlow"]()
    flow.hass = FakeHass()
    flow.flow_id = "flow1"
    return flow


@pytest.fixture(autouse=True)
def _zaehler_zuruecksetzen():
    ZAEHLER.aufrufe.clear()
    ZAEHLER.fehler = None
    ZAEHLER.verzoegerung = 0
    FakeConfigFlow.angelegt.clear()


def test_zweiter_aufruf_loest_nicht_erneut_ein():
    """Der External Step darf den Code nur einmal verbrennen."""
    async def ablauf():
        flow = _neuer_flow()
        methode = flow.async_step_login
        await flow.async_step_user(None)         # Hinweis-Schritt
        await flow.async_step_user({})           # Absenden -> External Step
        erst = await methode({"code": "CODE123"})
        zweit = await methode({"code": "CODE123"})
        return flow, erst, zweit

    flow, erst, zweit = asyncio.run(ablauf())
    assert len(ZAEHLER.aufrufe) == 1, f"Code {len(ZAEHLER.aufrufe)}x eingelöst"
    assert ZAEHLER.aufrufe[0] == ("CODE123", "VERIFIER")
    assert erst["type"] == zweit["type"] == "external_done"
    assert flow._login is not None


def test_gleichzeitige_treiber_loesen_nur_einmal_ein():
    """Auch zwei *parallele* Aufrufe teilen sich eine Einlösung."""
    async def ablauf():
        flow = _neuer_flow()
        ZAEHLER.verzoegerung = 0.05           # Netz-Latenz nachbilden
        await flow.async_step_user({})
        await asyncio.gather(
            flow.async_step_login({"code": "CODE123"}),
            flow.async_step_login({"code": "CODE123"}),
        )
        return flow

    flow = asyncio.run(ablauf())
    assert len(ZAEHLER.aufrufe) == 1, f"Code {len(ZAEHLER.aufrufe)}x eingelöst"
    assert flow._login is not None


def test_finish_macht_keinen_netzverkehr_und_legt_eintrag_an():
    async def ablauf():
        flow = _neuer_flow()
        await flow.async_step_user({})
        await flow.async_step_login({"code": "CODE123"})
        vorher = len(ZAEHLER.aufrufe)
        ergebnis = await flow.async_step_finish()
        return ergebnis, vorher, len(ZAEHLER.aufrufe)

    ergebnis, vorher, nachher = asyncio.run(ablauf())
    assert vorher == nachher == 1, "finish darf den Code nicht erneut einlösen"
    assert ergebnis["type"] == "create_entry"
    assert ergebnis["title"] == "Georg"
    assert ergebnis["data"][CONST["CONF_JWT"]] == "JWT"


def test_finish_zweimal_ergibt_genau_einen_eintrag():
    """Der Fehler aus v0.4.0: zwei Treiber im Abschluss-Schritt.

    Dann darf der Code nur einmal eingelöst werden UND es darf nur ein Eintrag
    entstehen. Der zweite Aufruf läuft wie in HA in ``already_configured``.
    """
    async def ablauf():
        flow = _neuer_flow()
        await flow.async_step_user({})
        await flow.async_step_login({"code": "CODE123"})
        erst = await flow.async_step_finish()
        try:
            zweit = await flow.async_step_finish()
        except AbortFlow as err:
            zweit = {"type": "abort", "reason": err.reason}
        return flow, erst, zweit

    flow, erst, zweit = asyncio.run(ablauf())
    assert len(ZAEHLER.aufrufe) == 1, "Code mehrfach eingelöst"
    assert FakeConfigFlow.angelegt == ["42"], "es muss genau ein Eintrag entstehen"
    assert erst["type"] == "create_entry"
    assert zweit == {"type": "abort", "reason": "already_configured"}


def test_finish_beansprucht_den_abschluss():
    """``finish`` markiert sich, damit die Empfangs-Adresse sich heraushält."""
    async def ablauf():
        flow = _neuer_flow()
        await flow.async_step_user({})
        await flow.async_step_login({"code": "CODE123"})
        vorher = CONST["DATA_FLOW_FINISHING"] in flow.hass.data.get(CONST["DOMAIN"], {})
        await flow.async_step_finish()
        return flow, vorher

    flow, vorher = asyncio.run(ablauf())
    assert vorher is False, "vor finish darf nichts beansprucht sein"
    assert "flow1" in flow.hass.data[CONST["DOMAIN"]][CONST["DATA_FLOW_FINISHING"]]


def test_async_remove_raeumt_auf():
    """Bricht der Nutzer ab, dürfen Token und Beanspruchung nicht liegenbleiben."""
    async def ablauf():
        flow = _neuer_flow()
        await flow.async_step_user({})
        await flow.async_step_login({"code": "CODE123"})
        await flow.async_step_finish()
        flow.async_remove()
        return flow

    flow = asyncio.run(ablauf())
    daten = flow.hass.data[CONST["DOMAIN"]]
    assert "flow1" not in daten[CONST["DATA_FLOW_FINISHING"]]
    assert "flow1" not in daten.get(CONST["DATA_FLOW_TOKENS"], {})


def test_fehlgeschlagene_einloesung_wird_gemerkt_und_nicht_wiederholt():
    """invalid_grant einmal -> finish bricht ab, ohne es noch einmal zu versuchen."""
    async def ablauf():
        flow = _neuer_flow()
        ZAEHLER.fehler = McAuthError("Code-Einlösung fehlgeschlagen: 400 invalid_grant")
        await flow.async_step_user({})
        await flow.async_step_login({"code": "CODE123"})
        return await flow.async_step_finish()

    ergebnis = asyncio.run(ablauf())
    assert len(ZAEHLER.aufrufe) == 1, "nach einem Fehlschlag kein zweiter Versuch"
    assert ergebnis == {"type": "abort", "reason": "invalid_auth"}


def test_netzfehler_meldet_cannot_connect():
    async def ablauf():
        flow = _neuer_flow()
        ZAEHLER.fehler = OSError("Netz weg")
        await flow.async_step_user({})
        await flow.async_step_login({"code": "CODE123"})
        return await flow.async_step_finish()

    assert asyncio.run(ablauf()) == {"type": "abort", "reason": "cannot_connect"}


def test_finish_ohne_einloesung_bricht_ab():
    """Sollte nie vorkommen – aber dann kein stiller Erfolg."""
    async def ablauf():
        flow = _neuer_flow()
        return await flow.async_step_finish()

    assert asyncio.run(ablauf()) == {"type": "abort", "reason": "invalid_auth"}


# --- Hinweis-Schritt vor dem External Step (v0.4.2) -------------------------


def test_hinweis_schritt_oeffnet_noch_nichts():
    """UX-Regression aus v0.4.0: HA sprang sofort in den External Step.

    Der erste Aufruf muss ein Formular zeigen – und dabei weder einen state
    anlegen noch die Lidl-Seite öffnen.
    """
    async def ablauf():
        flow = _neuer_flow()
        return flow, await flow.async_step_user(None)

    flow, ergebnis = asyncio.run(ablauf())
    assert ergebnis["type"] == "form"
    assert ergebnis["step_id"] == "user"
    assert "url" not in ergebnis
    assert flow.hass.data.get(CONST["DOMAIN"], {}).get(CONST["DATA_FLOW_TOKENS"], {}) == {}


def test_nach_absenden_kommt_der_external_step():
    async def ablauf():
        flow = _neuer_flow()
        await flow.async_step_user(None)
        return await flow.async_step_user({})

    ergebnis = asyncio.run(ablauf())
    assert ergebnis["type"] == "external"
    # Die step_id muss "login" sein, sonst findet der Code-Rückruf den Schritt nicht.
    assert ergebnis["step_id"] == "login"
    assert ergebnis["url"].startswith("https://accounts.lidl.com/connect/authorize")


def test_code_geht_an_den_login_schritt():
    """Die Empfangs-Adresse ruft über die step_id "login" wieder herein."""
    async def ablauf():
        flow = _neuer_flow()
        await flow.async_step_user(None)
        await flow.async_step_user({})
        return flow, await flow.async_step_login({"code": "CODE123"})

    flow, ergebnis = asyncio.run(ablauf())
    assert ergebnis == {"type": "external_done", "step_id": "finish"}
    assert len(ZAEHLER.aufrufe) == 1
    assert flow._login is not None
