"""Eigene Rezepte und Reinigungsprogramm (Hinweise aus Issue #12)."""
import asyncio
import json
import sys
from pathlib import Path

import pytest

sys.path.append(str(Path(__file__).resolve().parents[1] / "custom_components" / "monsieur_cuisine"))

from mcbridge.client import McApiError, McClient  # noqa: E402
from mcbridge.status import DEVICE_MODE, decode_extra_info  # noqa: E402
from mcbridge.steps import schritt_info  # noqa: E402

EIGENES = {"id": 9, "servingSizes": [{"id": 1, "steps": [
    {"step": 1, "title": "Teig  kneten", "description": ""},
    {"step": 2, "title": "Backen", "description": "30 Minuten backen"}]}]}


class FakeClient(McClient):
    def __init__(self, status):
        self.status, self.pfade = status, []

    async def _request(self, method, path, **kw):
        self.pfade.append(path)
        if path.startswith("api/v2/") and self.status:
            raise McApiError(self.status, None, "Recipe is not published")
        return {"recipe": EIGENES}


def test_eigenes_rezept_nach_409():
    client = FakeClient(409)
    assert asyncio.run(client.get_recipe_for_steps(9)) == EIGENES
    assert client.pfade == ["api/v2/recipes/9", "api/v3/auth/user/recipes/9"]


def test_katalog_rezept_ohne_umweg():
    client = FakeClient(None)
    asyncio.run(client.get_recipe_for_steps(9))
    assert client.pfade == ["api/v2/recipes/9"]


def test_andere_fehler_bleiben_fehler():
    with pytest.raises(McApiError):
        asyncio.run(FakeClient(500).get_recipe_for_steps(9))


def test_schritttitel_aus_title():
    assert schritt_info(EIGENES, 1, 1) == {
        "schritte_gesamt": 2, "text": "Teig kneten", "titel": "Teig kneten"}
    assert schritt_info(EIGENES, 1, 2)["text"] == "30 Minuten backen"


def test_reinigungsprogramm():
    assert DEVICE_MODE[7] == "reinigen"
    assert decode_extra_info(json.dumps({"cookMode": 122})).cook_mode == "reinigen"
