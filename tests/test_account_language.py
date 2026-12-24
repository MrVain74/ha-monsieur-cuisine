"""Einkaufsliste/Planer liegen je Sprache in der Cloud (Issues #4, #11).

Nachgestellt nach dem Befund am echten polnischen Konto: ``de-DE`` liefert eine
leere Liste ohne Fehler, ``pl-PL`` die richtige; das Rezept dazu gibt es unter
``de-DE`` gar nicht (HTTP 404).
"""
import asyncio
import datetime as dt
import types

import pytest

from test_live_reconnect import FakeAuth, _load_coordinator

NS = _load_coordinator()

from mcbridge.client import McClient  # noqa: E402
from mcbridge.locale import ACCOUNT_LANGUAGES, language_candidates  # noqa: E402

LEER = {"shoppingListRecipes": [], "shoppingListCustomItems": []}
VOLL = {"shoppingListRecipes": [{"id": 1}], "shoppingListCustomItems": []}


class FakeClient:
    """Cloud mit Einträgen in genau einer Sprache."""

    def __init__(self, liste=None, planer=None, kaputt=()):
        self.liste, self.planer, self.kaputt = liste, planer, kaputt
        self.sprachen = []

    async def get_shopping_list(self, language=None):
        self.sprachen.append(language)
        if language in self.kaputt:
            raise NS["McApiError"](422, 30001, "Invalid language")
        return VOLL if language == self.liste else LEER

    async def get_weekly_planner(self, start, ende, language=None):
        return {"weeklyPlanner": [{"id": 7}] if language == self.planer else []}

    async def get_recipe(self, recipe_id, language=None):
        self.sprachen.append(language)
        if language != self.liste:
            raise NS["McApiError"](404, 40001, "Recipe not found")
        return {"id": recipe_id, "language": language}


def _konto(client, ha_sprache="pl", **options):
    hass = types.SimpleNamespace(config=types.SimpleNamespace(language=ha_sprache))
    return NS["McAccountCoordinator"](hass, types.SimpleNamespace(options=options), client)


def _lesen(konto):
    return asyncio.run(konto._async_update_data())


@pytest.mark.parametrize("ha,erwartet", [
    ("pl", ["pl-PL", "de-DE", "en-US"]),
    ("de", ["de-DE", "en-US"]),
    ("en-GB", ["en-US", "de-DE"]),       # en-GB kennt der Dienst nicht
    ("pt_BR", ["pt-PT", "de-DE", "en-US"]),
    ("ja", ["de-DE", "en-US"]),          # keine App-Sprache
    (None, ["de-DE", "en-US"]),
])
def test_kandidaten(ha, erwartet):
    assert language_candidates(ha) == erwartet
    assert set(erwartet) <= set(ACCOUNT_LANGUAGES.values())


def test_polnisches_konto_findet_seine_liste():
    client = FakeClient(liste="pl-PL")
    konto = _konto(client)
    assert _lesen(konto)["shopping"] == VOLL
    assert client.sprachen == ["pl-PL"]
    assert konto.languages == ["pl-PL"]


def test_deutsches_konto_mit_englischem_ha_bleibt_heil():
    """Bisheriges Verhalten (de-DE) darf für Bestandsnutzer nicht wegbrechen."""
    client = FakeClient(liste="de-DE")
    konto = _konto(client, "en")
    assert _lesen(konto)["shopping"] == VOLL
    _lesen(konto)                                       # danach ohne Umweg
    assert client.sprachen == ["en-US", "de-DE", "de-DE"]


def test_nur_planer_gefuellt_zaehlt_auch():
    konto = _konto(FakeClient(planer="de-DE"), "it")
    assert _lesen(konto)["planner"] == [{"id": 7}]
    assert konto.languages == ["de-DE"]


def test_leeres_konto_sucht_nur_selten():
    client = FakeClient()
    konto = _konto(client)
    _lesen(konto)
    assert client.sprachen == ["pl-PL", "de-DE", "en-US"]
    _lesen(konto)
    assert client.sprachen[3:] == ["pl-PL"]             # kein zweiter Rundgang
    konto._letzte_suche -= NS["LANGUAGE_SEARCH_INTERVAL"] + dt.timedelta(seconds=1)
    _lesen(konto)
    assert client.sprachen[4:] == ["pl-PL", "de-DE", "en-US"]


def test_abgelehnte_ausweichsprache_stoert_nicht():
    konto = _konto(FakeClient(liste="en-US", kaputt=("de-DE",)))
    assert _lesen(konto)["shopping"] == VOLL


def test_feste_sprache_wird_nicht_verlassen():
    client = FakeClient(liste="de-DE")
    konto = _konto(client, account_language="ro-RO")
    assert _lesen(konto)["shopping"] == LEER
    assert client.sprachen == ["ro-RO"]


def test_rezept_wird_in_seiner_sprache_geladen():
    client = FakeClient(liste="de-DE")
    live = NS["McLiveCoordinator"](object(), None, FakeAuth(), client, account=_konto(client))
    live.async_update_listeners = lambda: None
    asyncio.run(live._rezept_laden(5))
    assert live.rezept == {"id": 5, "language": "de-DE"}
    assert client.sprachen == ["pl-PL", "de-DE"]


def test_sprache_landet_im_kopf_auch_nach_401():
    """Der zweite Versuch nach der Token-Erneuerung darf sie nicht verlieren."""
    koepfe = []

    class Antwort:
        def __init__(self, status):
            self.status = status

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        async def json(self, content_type=None):
            return {"code": 0, "data": LEER}

    def request(method, url, headers=None, **kw):
        koepfe.append(headers["accept-language"])
        return Antwort(401 if len(koepfe) == 1 else 200)

    async def ablauf():
        client = McClient(types.SimpleNamespace(request=request), FakeAuth())
        client._last_call = float("-inf")
        await client.get_shopping_list(language="pl-PL")
        await client.get_shopping_list()

    asyncio.run(ablauf())
    assert koepfe == ["pl-PL", "pl-PL", "de-DE"]
