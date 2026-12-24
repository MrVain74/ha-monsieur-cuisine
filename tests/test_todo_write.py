"""Einkaufsliste aus HA abhaken und löschen (Issue #2). HA-Module sind gestellt."""
import asyncio
import sys
import types
from pathlib import Path

import pytest

COMPONENT = Path(__file__).resolve().parents[1] / "custom_components" / "monsieur_cuisine"
sys.path.append(str(COMPONENT))

from mcbridge.client import McApiError, McClient  # noqa: E402


class HAError(Exception):
    def __init__(self, *args, translation_key=None, **kw):
        super().__init__(translation_key)


class Basis:
    def __class_getitem__(cls, item):
        return cls

    def __init__(self, coordinator):
        self.coordinator = coordinator


def _todo_laden():
    fakes = {
        "homeassistant": {},
        "homeassistant.components": {},
        "homeassistant.components.todo": {
            "TodoItem": types.SimpleNamespace, "TodoListEntity": object,
            "TodoItemStatus": types.SimpleNamespace(COMPLETED="completed", NEEDS_ACTION="needs_action"),
            "TodoListEntityFeature": types.SimpleNamespace(UPDATE_TODO_ITEM=4, DELETE_TODO_ITEM=2)},
        "homeassistant.config_entries": {"ConfigEntry": object},
        "homeassistant.core": {"HomeAssistant": object},
        "homeassistant.exceptions": {"HomeAssistantError": HAError},
        "homeassistant.helpers": {},
        "homeassistant.helpers.device_registry": {"DeviceInfo": dict},
        "homeassistant.helpers.entity_platform": {"AddEntitiesCallback": object},
        "homeassistant.helpers.update_coordinator": {"CoordinatorEntity": Basis},
        "aiohttp": {"ClientError": OSError},
        "coordinator": {"McAccountCoordinator": object},
        "entity": {"main_device_id": lambda c: None},
    }
    vorher = {name: sys.modules.get(name) for name in fakes}
    for name, felder in fakes.items():
        sys.modules[name] = types.ModuleType(name)
        vars(sys.modules[name]).update(felder)
    try:
        ns = {"__name__": "mctodo"}
        quelle = (COMPONENT / "todo.py").read_text(encoding="utf-8").replace("from .", "from ")
        exec(compile(quelle, "todo.py", "exec"), ns)
    finally:
        for name, mod in vorher.items():
            if mod is None:
                sys.modules.pop(name)
            else:
                sys.modules[name] = mod
    return ns


McShoppingList = _todo_laden()["McShoppingList"]


class FakeClient(McClient):
    """Echte Methoden, aber statt zu senden wird mitgeschrieben."""

    def __init__(self, fehler=None):
        self.gesendet, self.fehler = [], fehler

    async def _request(self, method, path, *, json=None, **kw):
        self.gesendet.append((method, path, json))
        if self.fehler:
            raise self.fehler


class FakeCoordinator:
    last_update_success = True

    def __init__(self):
        self.gelesen = 0
        self.data = {"shopping": {
            "shoppingListRecipes": [{"id": 50, "recipe": {"ingredients": [
                {"id": 1, "name": "Mehl", "amount": "1", "unit": "kg", "isTicked": False}]}}],
            "shoppingListCustomItems": [
                {"id": 1, "name": "Salz", "amount": "", "isTicked": True},
                {"id": 2, "name": "Seife", "amount": "", "isTicked": False}],
        }}

    async def async_refresh(self):
        self.gelesen += 1


@pytest.fixture
def liste():
    return McShoppingList(FakeCoordinator(), FakeClient(), "entry")


def _abhaken(liste, uid, status="completed", summary=None):
    asyncio.run(liste.async_update_todo_item(
        types.SimpleNamespace(uid=uid, status=status, summary=summary)))


def test_zutat_und_freier_eintrag_mit_gleicher_id(liste):
    assert [i.uid for i in liste.todo_items] == ["r:1", "c:1", "c:2"]
    _abhaken(liste, "r:1", summary="1 kg Mehl")
    _abhaken(liste, "c:1", "needs_action")
    assert liste._client.gesendet == [
        ("PATCH", "api/v1/users/shoppingList/recipes/50/ingredients/1", {"isTicked": True}),
        ("PATCH", "api/v1/users/shoppingList/customItems/1", {"isTicked": False}),
    ]
    assert liste.coordinator.gelesen == 2


def test_unveraendert_sendet_nichts(liste):
    _abhaken(liste, "c:1")
    assert liste._client.gesendet == [] and liste.coordinator.gelesen == 0


def test_freie_eintraege_loeschen(liste):
    asyncio.run(liste.async_delete_todo_items(["c:1", "c:2"]))
    assert [g[:2] for g in liste._client.gesendet] == [
        ("DELETE", "api/v1/users/shoppingList/customItems/1"),
        ("DELETE", "api/v1/users/shoppingList/customItems/2")]
    assert liste.coordinator.gelesen == 1


def test_rezept_zutat_loeschen_abgelehnt_bevor_etwas_weg_ist(liste):
    with pytest.raises(HAError, match="shopping_delete_ingredient"):
        asyncio.run(liste.async_delete_todo_items(["c:1", "r:1"]))
    assert liste._client.gesendet == []


def test_umbenennen_und_unbekannt_abgelehnt(liste):
    with pytest.raises(HAError, match="shopping_rename_unsupported"):
        _abhaken(liste, "c:2", summary="Shampoo")
    with pytest.raises(HAError, match="shopping_item_unknown"):
        _abhaken(liste, "c:99")
    assert liste._client.gesendet == []


def test_fehler_der_cloud_wird_gemeldet_und_neu_gelesen(liste):
    liste._client.fehler = McApiError(500, None, "kaputt")
    with pytest.raises(HAError, match="shopping_write_failed"):
        _abhaken(liste, "c:2")
    assert liste.coordinator.gelesen == 1
