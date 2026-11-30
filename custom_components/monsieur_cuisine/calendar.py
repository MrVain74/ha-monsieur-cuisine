"""Wochenplaner des Kontos als Home-Assistant-Kalender (``calendar``).

Der Planer kennt nur Tagesfächer (``plannedTime`` = ``"YYYY-MM-DD HH:MM:SS"``,
Uhrzeit stets 00:00:00). Darum **Ganztagstermine** (``date``, nicht
``datetime``) – sonst verschiebt die Zeitzonen-Umrechnung den Eintrag auf den
Vortag. Die Aufbereitung steckt HA-frei in ``mcbridge/account.py``.

Der Coordinator hält ein Vorschaufenster (ab heute, ~1 Monat) für den Zustand
der Entität. Für beliebige Zeiträume (Kalender-Ansicht) fragt
``async_get_events`` selbst nach – in ≤1-Monats-Scheiben, weil die API je Abruf
höchstens eine Monatsspanne erlaubt.
"""
from __future__ import annotations

from datetime import datetime, timedelta

import aiohttp

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .const import DATA_ACCOUNT, DOMAIN
from .coordinator import McAccountCoordinator
from .entity import main_device_id
from .mcbridge.account import PlannerEvent, planner_events, planner_windows
from .mcbridge.client import McApiError, McClient

def _als_event(ev: PlannerEvent) -> CalendarEvent:
    return CalendarEvent(
        start=ev.day,
        end=ev.day + timedelta(days=1),  # Ganztag: Ende ist exklusiv
        summary=ev.title,
        description=ev.description,
        uid=ev.uid,
    )


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, add: AddEntitiesCallback) -> None:
    daten = hass.data[DOMAIN][entry.entry_id]
    add([McWeeklyPlanner(daten[DATA_ACCOUNT], daten["client"], entry.entry_id,
                         main_device_id(daten["coordinator"]))])


MAX_PLANNER_DAYS = 400

class McWeeklyPlanner(CoordinatorEntity[McAccountCoordinator], CalendarEntity):
    """Der Wochenplaner als Ganztags-Kalender."""

    _attr_has_entity_name = True
    _attr_translation_key = "weekly_planner"
    _attr_icon = "mdi:calendar-week"

    def __init__(self, coordinator: McAccountCoordinator, client: McClient, entry_id: str,
                 device_id: str | None = None) -> None:
        super().__init__(coordinator)
        self._client = client
        self._attr_unique_id = f"{entry_id}_weekly_planner"
        if device_id:
            self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, device_id)})

    @property
    def available(self) -> bool:
        return super().available and (self.coordinator.data or {}).get("planner") is not None

    @property
    def event(self) -> CalendarEvent | None:
        """Der nächste anstehende Termin (heute oder später)."""
        heute = dt_util.now().date()
        kommende = sorted(
            (ev for ev in planner_events((self.coordinator.data or {}).get("planner"), self._client.language)
             if ev.day >= heute),
            key=lambda e: e.day,
        )
        return _als_event(kommende[0]) if kommende else None

    async def async_get_events(
        self, hass: HomeAssistant, start_date: datetime, end_date: datetime
    ) -> list[CalendarEvent]:
        """Termine im angefragten Zeitraum, in ≤1-Monats-Scheiben geholt."""
        gefunden: dict[str, PlannerEvent] = {}
        if dt_util.as_utc(end_date) <= dt_util.as_utc(start_date):
            return []
        # Calendar windows arrive as instants. Query every overlapping HA-local day.
        first_day = dt_util.as_local(start_date).date()
        last_day = dt_util.as_local(dt_util.as_utc(end_date) - timedelta(microseconds=1)).date()
        # A calendar card asks for weeks or months; cap very long ranges to limit cloud requests.
        last_day = min(last_day, first_day + timedelta(days=MAX_PLANNER_DAYS))
        for start, ende in planner_windows(first_day, last_day + timedelta(days=1), dt_util.DEFAULT_TIME_ZONE):
            try:
                data = await self._client.get_weekly_planner(start, ende)
            except (McApiError, aiohttp.ClientError, TimeoutError) as err:
                raise HomeAssistantError("Unable to read the Monsieur Cuisine weekly planner") from err
            for ev in planner_events(data["weeklyPlanner"], self._client.language):
                gefunden[ev.uid] = ev

        return [_als_event(ev) for ev in sorted(gefunden.values(), key=lambda event: event.day)
                if first_day <= ev.day <= last_day]
