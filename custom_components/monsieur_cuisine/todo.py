"""Einkaufsliste des Kontos als Home-Assistant-Aufgabenliste (``todo``).

Zwei Quellen in einer Liste: Rezept-Zutaten (verschachtelt unter
``shoppingListRecipes[].recipe.ingredients[]``) und freie Einträge
(``shoppingListCustomItems[]``). Die Aufbereitung steckt HA-frei in
``mcbridge/account.py``; hier wird nur in ``TodoItem`` gewickelt.

Abhaken geht für alle Zeilen, Löschen nur für freie Einträge: Eine einzelne
Rezept-Zutat kann auch die Hersteller-App nicht entfernen, nur das ganze Rezept.
Nach jedem Schreiben wird die Liste neu gelesen – angezeigt wird immer der Stand
der Cloud.
"""
from __future__ import annotations

import aiohttp

from homeassistant.components.todo import (
    TodoItem,
    TodoItemStatus,
    TodoListEntity,
    TodoListEntityFeature,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DATA_ACCOUNT, DOMAIN
from .coordinator import McAccountCoordinator
from .entity import main_device_id
from .mcbridge.account import ShoppingEntry, shopping_entries
from .mcbridge.client import McApiError, McClient


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, add: AddEntitiesCallback) -> None:
    daten = hass.data[DOMAIN][entry.entry_id]
    add([McShoppingList(daten[DATA_ACCOUNT], daten["client"], entry.entry_id,
                        main_device_id(daten["coordinator"]))])


class McShoppingList(CoordinatorEntity[McAccountCoordinator], TodoListEntity):
    """Die Einkaufsliste als eine HA-Aufgabenliste: abhaken und löschen."""

    _attr_has_entity_name = True
    _attr_translation_key = "shopping_list"
    _attr_icon = "mdi:cart"
    _attr_supported_features = (
        TodoListEntityFeature.UPDATE_TODO_ITEM | TodoListEntityFeature.DELETE_TODO_ITEM
    )

    def __init__(self, coordinator: McAccountCoordinator, client: McClient, entry_id: str,
                 device_id: str | None = None) -> None:
        super().__init__(coordinator)
        self._client = client
        self._attr_unique_id = f"{entry_id}_shopping_list"
        if device_id:
            self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, device_id)})

    @property
    def todo_items(self) -> list[TodoItem] | None:
        if not self.coordinator.last_update_success:
            return None
        shopping = (self.coordinator.data or {}).get("shopping")
        return [
            TodoItem(
                summary=e.summary,
                uid=e.uid,
                status=TodoItemStatus.COMPLETED if e.ticked else TodoItemStatus.NEEDS_ACTION,
            )
            for e in shopping_entries(shopping)
        ]

    def _eintraege(self, uid: str | None) -> list[ShoppingEntry]:
        """Zeilen zu einer ``uid`` aus dem zuletzt gelesenen Stand."""
        shopping = (self.coordinator.data or {}).get("shopping")
        gefunden = [e for e in shopping_entries(shopping) if e.uid == uid]
        # Ohne IDs ließe sich die Zeile nicht sicher zuordnen.
        if not gefunden or any(
            e.item_id is None or (e.uid.startswith("r:") and e.recipe_item_id is None) for e in gefunden
        ):
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="shopping_item_unknown")
        return gefunden

    async def async_update_todo_item(self, item: TodoItem) -> None:
        """Abhaken oder wieder öffnen. Umbenennen kann die Cloud nicht."""
        eintraege = self._eintraege(item.uid)
        if item.summary is not None and item.summary != eintraege[0].summary:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="shopping_rename_unsupported")
        abgehakt = item.status == TodoItemStatus.COMPLETED
        await self._schreiben([
            (self._client.tick_custom_item, e.item_id, abgehakt) if e.recipe_item_id is None
            else (self._client.tick_recipe_ingredient, e.recipe_item_id, e.item_id, abgehakt)
            for e in eintraege if e.ticked != abgehakt
        ])

    async def async_delete_todo_items(self, uids: list[str]) -> None:
        """Freie Einträge löschen – geprüft wird alles vor dem ersten Schreiben."""
        eintraege = [e for uid in uids for e in self._eintraege(uid)]
        if any(e.recipe_item_id is not None for e in eintraege):
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="shopping_delete_ingredient")
        await self._schreiben([(self._client.delete_custom_item, e.item_id) for e in eintraege])

    async def _schreiben(self, aufrufe: list[tuple]) -> None:
        if not aufrufe:
            return
        try:
            for methode, *werte in aufrufe:
                await methode(*werte)
        except (McApiError, aiohttp.ClientError, TimeoutError) as err:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="shopping_write_failed",
                                     translation_placeholders={"error": str(err)}) from err
        finally:
            # Sofort (nicht verzögert) neu lesen, damit die Liste den echten Stand zeigt.
            await self.coordinator.async_refresh()
