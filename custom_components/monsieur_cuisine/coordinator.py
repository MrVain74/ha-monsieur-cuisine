"""Regelmäßiger Abruf von Gerät und Rezeptanzahl, plus Live-Status (Push)."""
from __future__ import annotations

import asyncio
import logging
from contextlib import suppress
from datetime import datetime, timedelta
from typing import Any

from aiohttp import ClientError

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util
from homeassistant.util.dt import utcnow

from .const import (
    ACCOUNT_UPDATE_INTERVAL,
    DOMAIN,
    LIVE_MODEL,
    LIVE_RETRY_MAX,
    LIVE_RETRY_START,
    LIVE_STALE_AFTER,
    LIVE_WATCHDOG,
    PLANNER_WINDOW_DAYS,
    UPDATE_INTERVAL,
)
from .mcbridge.account import planner_event, planner_windows
from .mcbridge.client import McApiError, McAuthError, McClient
from .mcbridge.grpcstatus import GRPC_HOST, DeviceStatus, stream_device_status
from .mcbridge.status import DeviceLiveStatus, decode_status
from .mcbridge.recipe_requests import RecipeRequests, _event_seconds

_LOGGER = logging.getLogger(__name__)


class McCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, client: McClient) -> None:
        super().__init__(hass, _LOGGER, name=DOMAIN, update_interval=UPDATE_INTERVAL, config_entry=entry)
        self.client = client

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            polled_at = utcnow()
            devices = await self.client.get_devices()
            recipes = await self.client.list_own_recipes(size=1)
        except McAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except McApiError as err:
            raise UpdateFailed(str(err)) from err
        runtime = self.hass.data.get(DOMAIN, {}).get(self.config_entry.entry_id, {})
        if live := runtime.get("live"):
            for device in devices:
                if device.get("iotConnectionStatus") == "DISCONNECT":
                    live.invalidate_before(device.get("id"), polled_at)
        return {
            "polled_at": polled_at,
            "devices": {d.get("id"): d for d in devices},
            "own_recipes": recipes.get("total", 0),
        }


class McAccountCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Konto-Daten: Einkaufsliste und Wochenplaner-Fenster.

    Beide ändern sich selten; ein ruhiger Abruf reicht. Der Planer wird nur für
    ein Vorschaufenster (ab heute, ~1 Monat) geholt – für beliebige Zeiträume
    fragt die Kalender-Entität selbst nach (``async_get_events``), denn die API
    erlaubt je Abruf höchstens eine Monatsspanne.
    """

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, client: McClient) -> None:
        super().__init__(hass, _LOGGER, name=f"{DOMAIN}_account",
                         update_interval=ACCOUNT_UPDATE_INTERVAL, config_entry=entry)
        self.client = client

    async def _async_update_data(self) -> dict[str, Any]:
        data: dict[str, Any] = {"shopping": None, "planner": None}
        try:
            data["shopping"] = await self.client.get_shopping_list()
        except McAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except (McApiError, ClientError, TimeoutError) as err:
            _LOGGER.warning("MC account: shopping list unavailable: %s", err)

        first = dt_util.now().date()
        end = first + timedelta(days=PLANNER_WINDOW_DAYS)
        rows = {}
        try:
            for lower, upper in planner_windows(first, end, dt_util.DEFAULT_TIME_ZONE):
                page = await self.client.get_weekly_planner(lower, upper)
                for row in page["weeklyPlanner"]:
                    event = planner_event(row)
                    if event and first <= event.day < end:
                        rows[event.uid] = row
            data["planner"] = list(rows.values())
        except McAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except (McApiError, ClientError, TimeoutError) as err:
            if data["shopping"] is None:
                raise UpdateFailed(str(err)) from err
            _LOGGER.warning("MC account: weekly planner unavailable: %s", err)
        return data


class McLiveCoordinator(DataUpdateCoordinator[dict[str, DeviceLiveStatus]]):
    """Live-Status des Geräts – Push über den gRPC-Strom, kein Abrufintervall.

    ``loginDeviceStatus`` ist ein Server-Stream: der Dienst schickt bei jeder
    Zustandsänderung eine Meldung. Deshalb kein ``update_interval``, sondern
    eine Hintergrundaufgabe, die den Strom offen hält und jede Meldung per
    ``async_set_updated_data`` an die Entitäten weitergibt.

    Der Strom endet regelmäßig von allein – spätestens wenn der JWT abläuft
    oder das Gerät sich abschaltet. Darum wird mit wachsender Wartezeit neu
    verbunden und der Token vor jedem Versuch frisch geholt.
    """

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, auth: Any,
                 client: McClient | None = None) -> None:
        super().__init__(hass, _LOGGER, name=f"{DOMAIN}_live", config_entry=entry)
        self._auth = auth
        self.recipe_requests = RecipeRequests(auth.companion_app_id, lambda: self.async_update_listeners())
        # Für das Nachladen der Rezeptschritte; ohne Client bleibt der
        # Schritt-Sensor bei der blanken Nummer.
        self._client = client
        self.data = {}
        self.recipes: dict[str, dict] = {}
        self._recipe_ids: dict[str, int] = {}
        self._recipe_tasks: dict[str, asyncio.Task] = {}
        self.last_usable: dict[str, datetime] = {}
        self.disconnected_at: dict[str, datetime] = {}
        self.automatic_step_end: set[str] = set()
        self._invalidated_stamp: dict[str, float] = {}
        self._last_stamp: dict[str, float] = {}
        self._expiry: dict[str, asyncio.TimerHandle] = {}
        self._task: asyncio.Task | None = None
        self.connected = False
        self.device_id: str | None = None
        self.device_model: str | None = None
        self._fremde_modelle: set[str] = set()

    @callback
    def async_start(self) -> None:
        """Hintergrundaufgabe starten (wird mit dem Config-Entry beendet)."""
        if self._task is None and self.config_entry is not None:
            self._task = self.config_entry.async_create_background_task(
                self.hass, self._laufen(), name=f"{DOMAIN}_live_stream"
            )

    async def async_stop(self) -> None:
        self.recipe_requests.close()
        for timer in self._expiry.values():
            timer.cancel()
        self._expiry.clear()
        for task in self._recipe_tasks.values():
            task.cancel()
        await asyncio.gather(*self._recipe_tasks.values(), return_exceptions=True)
        if self._task is not None:
            self._task.cancel()
            with suppress(asyncio.CancelledError):
                await self._task
            self._task = None

    @callback
    def _expire(self, device: str) -> None:
        self._expiry.pop(device, None)
        self._ensure_recipe(device, 0)
        if device in self._last_stamp:
            self._invalidated_stamp[device] = self._last_stamp[device]
        if self.data.pop(device, None) is not None:
            self.async_update_listeners()

    def invalidate_before(self, device: str, when: datetime) -> None:
        if device in self.data and self.last_usable[device] <= when:
            self._expiry[device].cancel()
            self._expire(device)

    def connection_state(self, device: str, poll: str | None, polled_at: datetime | None) -> bool | None:
        observations = []
        if polled_at and poll in ("CONNECT", "DISCONNECT"):
            observations.append((polled_at, poll == "CONNECT"))
        if device in self.data:
            observations.append((self.last_usable[device], True))
        if when := self.disconnected_at.get(device):
            observations.append((when, False))
        if not observations:
            return None
        when, connected = max(observations, key=lambda observation: (observation[0], not observation[1]))
        if not connected and device in self.last_usable and when < self.last_usable[device]:
            return None
        return connected

    async def _laufen(self) -> None:
        wartezeit = LIVE_RETRY_START
        erster = True
        while True:
            sauber = False  # Strom ging normal zu Ende (kein Fehler)
            agen = None
            try:
                # Vor jedem **Neu**aufbau einen frischen JWT erzwingen. Sonst
                # liefe der Strom nach langer Geräte-Pause mit abgelaufenem Token
                # ins Leere (``token()`` erneuert von sich aus nur, wenn der
                # Token fehlt, nicht wenn er abgelaufen ist). Beim allerersten
                # Verbinden nutzen wir den gespeicherten Token unverändert.
                if not erster:
                    self._auth.access_token = None
                token = await self._auth.token()
                erster = False
                _LOGGER.debug("MC-Live: verbinde mit %s", GRPC_HOST)
                agen = stream_device_status(
                    token, int(self._auth.user_id or 0), self._auth.companion_app_id
                ).__aiter__()
                while True:
                    # Watchdog: Kommt zu lange nichts, bauen wir neu auf (mit
                    # frischem Token). Zusammen mit dem Keepalive am Kanal fängt
                    # das stillgelegte Verbindungen ab, die sich nach langer
                    # Geräte-Pause sonst nie von selbst erholen.
                    try:
                        meldung = await asyncio.wait_for(
                            agen.__anext__(), timeout=LIVE_WATCHDOG.total_seconds()
                        )
                    except StopAsyncIteration:
                        _LOGGER.debug("MC-Live: Strom regulär beendet")
                        sauber = True
                        break
                    except asyncio.TimeoutError:
                        _LOGGER.debug(
                            "MC-Live: %s ohne Meldung → Neuaufbau mit frischem Token",
                            LIVE_WATCHDOG,
                        )
                        sauber = True
                        break
                    self._verarbeiten(meldung)
                    wartezeit = LIVE_RETRY_START
            except asyncio.CancelledError:
                raise
            except Exception as err:  # noqa: BLE001 – Strom darf nie HA mitnehmen
                _LOGGER.debug("MC-Live: Strom abgebrochen: %s", err)
            finally:
                if agen is not None:
                    with suppress(Exception):
                        await agen.aclose()
            self.connected = False
            self.recipe_requests.clear_connections()
            for device in list(self._expiry):
                self._expiry[device].cancel()
                self._expire(device)
            # Ein sauberes Ende (Watchdog/Stream-Ende) ist kein Fehler: kurz
            # warten und neu verbinden, ohne die Wartezeit hochzuziehen. Nur
            # echte Fehler laufen in die wachsende Wartezeit.
            if sauber:
                wartezeit = LIVE_RETRY_START
            await asyncio.sleep(wartezeit)
            if not sauber:
                wartezeit = min(wartezeit * 2, LIVE_RETRY_MAX)

    @callback
    def _verarbeiten(self, meldung: DeviceStatus) -> None:
        """Eine Meldung deuten und an die Entitäten geben."""
        self.device_id = meldung.device_id or self.device_id
        self.device_model = meldung.device_model or self.device_model
        self.connected = meldung.connected
        self.recipe_requests.receive(meldung)

        # Rohframe-Abzug (nur bei aktiviertem Debug-Log). Steht bewusst VOR der
        # Modell-Schranke, damit Tester anderer Modelle (MC Compact/Connect/Plus)
        # ihre Rohdaten mitloggen können, auch wenn wir sie noch nicht deuten.
        # Enthält modellabhängig Geräte-ID/Rezeptdaten – vor dem Teilen bitte
        # anonymisieren.
        _LOGGER.debug(
            "MC-Live Rohframe: model=%s connected=%s extraInfo=%s hexCommand=%s",
            meldung.device_model, meldung.connected,
            meldung.extra_info or "", meldung.hex_command or "",
        )

        # Modell-Schranke: nur der MC3.0 liefert einen Rahmen, den wir deuten
        # können. Andere Modelle werden einmal gemeldet und dann ignoriert.
        modell = meldung.device_model or ""
        if modell and LIVE_MODEL not in modell:
            if modell not in self._fremde_modelle:
                self._fremde_modelle.add(modell)
                _LOGGER.info(
                    "MC-Live: Modell %s wird übersprungen (gedeutet wird nur %s)",
                    modell, LIVE_MODEL,
                )
            return

        device = meldung.device_id
        if not device:
            return
        stamp = _event_seconds(meldung.event_timestamp)
        now = utcnow()
        if stamp and (stamp <= self._invalidated_stamp.get(device, 0)
                      or stamp < self._last_stamp.get(device, 0)
                      or not -30 <= now.timestamp() - stamp < LIVE_STALE_AFTER.total_seconds()):
            _LOGGER.debug("Ignoring expired or out-of-order device telemetry")
            return
        if meldung.iot_connection_status.upper() == "DISCONNECT":
            if stamp:
                self._last_stamp[device] = stamp
            self.disconnected_at[device] = now
            self._ensure_recipe(device, 0)
            if timer := self._expiry.pop(device, None):
                timer.cancel()
            if device in self._last_stamp:
                self._invalidated_stamp[device] = self._last_stamp[device]
            self.data.pop(device, None)
            self.async_update_listeners()
            return

        status = decode_status(meldung.hex_command or None, meldung.extra_info or None)
        _LOGGER.debug(
            "MC-Live: Quellen=%s Zustand=%s Ist=%s Ziel=%s Stufe=%s Rest=%s%s",
            status.sources, status.command_type, status.current_temp,
            status.target_temp, status.speed, status.remaining_seconds,
            f" Probleme={status.problems}" if status.problems else "",
        )
        if not status.usable:
            return
        previous = self.data.get(device)
        if (previous and previous.command_type == "step_done" and not status.command_type
                and status.step_index in (None, previous.step_index)
                and status.recipe_id in (None, previous.recipe_id)):
            status.command_type = "step_done"
        if status.command_type == "step_done" and previous and previous.command_type == "running":
            self.automatic_step_end.add(device)
        elif status.command_type != "step_done" or previous is None:
            self.automatic_step_end.discard(device)
        if stamp:
            self._last_stamp[device] = stamp
        self.last_usable[device] = now
        if timer := self._expiry.pop(device, None):
            timer.cancel()
        self._expiry[device] = asyncio.get_running_loop().call_later(
            LIVE_STALE_AFTER.total_seconds(), self._expire, device
        )
        self.data[device] = status
        self._ensure_recipe(device, status.recipe_id)
        self.async_set_updated_data(self.data)

    def _ensure_recipe(self, device: str, recipe_id: int | None) -> None:
        if recipe_id is None or recipe_id == self._recipe_ids.get(device):
            return
        if task := self._recipe_tasks.pop(device, None):
            task.cancel()
        self.recipes.pop(device, None)
        self._recipe_ids.pop(device, None)
        if recipe_id and self._client and self.config_entry:
            self._recipe_ids[device] = recipe_id
            self._recipe_tasks[device] = self.config_entry.async_create_background_task(
                self.hass, self._load_recipe(device, recipe_id), name=f"{DOMAIN}_recipe_{recipe_id}"
            )

    async def _load_recipe(self, device: str, recipe_id: int) -> None:
        try:
            recipe = await self._client.get_recipe_for_display(recipe_id)
        except Exception as err:
            _LOGGER.debug("MC-Live: Rezept %s nicht ladbar: %s", recipe_id, err)
            return
        if self._recipe_ids.get(device) == recipe_id:
            self.recipes[device] = recipe
            self.async_update_listeners()
