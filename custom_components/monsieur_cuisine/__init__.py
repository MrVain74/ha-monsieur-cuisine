"""Monsieur Cuisine (inoffiziell) – Rezepte aus Home Assistant aufs Gerät.

Inoffizielle Integration, keine Verbindung zu Lidl, SilverCrest oder Tecpal.
"""
from __future__ import annotations

import logging

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse
from homeassistant.helpers.typing import ConfigType
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import (
    ATTR_CONFIG_ENTRY_ID,
    ATTR_DRY_RUN,
    ATTR_RECIPE,
    ATTR_RECIPE_ID,
    ATTR_URL,
    CLOUD_LANGUAGES,
    CONF_REGION,
    LEGACY_REGION,
    CONF_COMPANION_APP_ID,
    CONF_JWT,
    CONF_USER_ID,
    DATA_ACCOUNT,
    DATA_LIVE,
    DOMAIN,
    EVENT_RECIPE_SENT,
    SERVICE_SEND_RECIPE,
)
from .migration import CURRENT_VERSION, migrate_data
from .coordinator import McAccountCoordinator, McCoordinator, McLiveCoordinator
from .http import ensure_views
from .mcbridge import STATUS_DRAFT, build_payload, from_html, from_schema_org
from .mcbridge.client import JwtAuth, McApiError, McClient

_LOGGER = logging.getLogger(__name__)
PLATFORMS = [Platform.BINARY_SENSOR, Platform.CALENDAR, Platform.SENSOR, Platform.TODO]

# Keine YAML-Konfiguration – Einrichtung nur über die Oberfläche (Config-Entries).
# Macht hassfest zufrieden (async_setup ohne eigenes Schema).
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Einmalige Einrichtung: Empfangs-Adresse und Anmelde-Hilfsseite."""
    hass.data.setdefault(DOMAIN, {})
    ensure_views(hass)
    return True

SEND_SCHEMA = vol.Schema(
    {
        vol.Exclusive(ATTR_URL, "quelle"): cv.url,
        vol.Exclusive(ATTR_RECIPE, "quelle"): dict,
        vol.Optional(ATTR_RECIPE_ID): vol.Coerce(int),
        vol.Optional(ATTR_CONFIG_ENTRY_ID): cv.string,
        vol.Optional(ATTR_DRY_RUN, default=False): cv.boolean,
    }
)


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Config-Eintrag auf das aktuelle Format heben.

    HA ruft das bei jedem Versionssprung des Eintrags auf – entscheidend fürs
    Update: Ein neuer Code darf das gespeicherte Format ändern, ohne dass sich
    der Nutzer neu anmelden muss. Die Anmeldung (Tokens) bleibt erhalten; nur
    die Felder ziehen um (siehe ``migration.migrate_data``).
    """
    _LOGGER.debug("MC-Migration: Eintrag Version %s", entry.version)
    if entry.version > CURRENT_VERSION:
        # Neuerer Eintrag als dieser Code (Herabstufung) – nicht migrierbar.
        _LOGGER.warning(
            "MC-Migration: Eintrag Version %s ist neuer als unterstützt (%s)",
            entry.version, CURRENT_VERSION,
        )
        return False
    if entry.version < CURRENT_VERSION:
        neu = migrate_data(entry.version, dict(entry.data))
        hass.config_entries.async_update_entry(entry, data=neu, version=CURRENT_VERSION)
        _LOGGER.info("MC-Migration: Eintrag auf Version %s gehoben", CURRENT_VERSION)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    session = async_get_clientsession(hass)

    def _save_jwt(jwt: str) -> None:
        # Der JWT wird ~stündlich erneuert → neuen Wert sofort speichern
        hass.config_entries.async_update_entry(entry, data={**entry.data, CONF_JWT: jwt})

    auth = JwtAuth(
        session,
        entry.data[CONF_JWT],
        entry.data[CONF_COMPANION_APP_ID],
        on_refresh=_save_jwt,
        user_id=entry.data.get(CONF_USER_ID),
    )
    client = McClient(session, auth, language=CLOUD_LANGUAGES[entry.data.get(CONF_REGION, LEGACY_REGION)])
    coordinator = McCoordinator(hass, entry, client)
    await coordinator.async_config_entry_first_refresh()

    # Konto-Daten (Einkaufsliste, Wochenplaner). Dürfen die Einrichtung nicht
    # aufhalten: ein Fehler lässt nur todo/calendar vorerst leer, der Rest läuft.
    account = McAccountCoordinator(hass, entry, client)
    await account.async_refresh()

    # Live-Status (Push über gRPC). Läuft neben dem regelmäßigen Abruf und
    # darf die Einrichtung nicht aufhalten: schlägt der Strom fehl, bleiben nur
    # die Live-Entitäten unbestimmt.
    live = McLiveCoordinator(hass, entry, auth, client)
    live.async_start()

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = {
        "client": client, "coordinator": coordinator,
        DATA_ACCOUNT: account, DATA_LIVE: live,
    }
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    _register_services(hass)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if ok:
        daten = hass.data[DOMAIN].pop(entry.entry_id, None) or {}
        if live := daten.get(DATA_LIVE):
            await live.async_stop()
    return ok


def _register_services(hass: HomeAssistant) -> None:
    if hass.services.has_service(DOMAIN, SERVICE_SEND_RECIPE):
        return

    async def send_recipe(call: ServiceCall) -> ServiceResponse:
        requested_id = call.data.get(ATTR_CONFIG_ENTRY_ID)
        runtime = hass.data.get(DOMAIN, {})
        entries = [runtime[entry.entry_id] for entry in hass.config_entries.async_entries(DOMAIN)
                   if entry.entry_id in runtime and requested_id in (None, entry.entry_id)]
        if not entries:
            raise HomeAssistantError("No matching Monsieur Cuisine account is loaded")
        if len(entries) > 1:
            raise HomeAssistantError("Select the Monsieur Cuisine account using config_entry_id")
        account = entries[0]
        client: McClient = account["client"]

        if url := call.data.get(ATTR_URL):
            session = async_get_clientsession(hass)
            async with session.get(url, headers={"user-agent": "Mozilla/5.0 (Home Assistant)"}) as resp:
                html = await resp.text()
            try:
                recipe = from_html(html, language=client.language)
            except ValueError as err:
                raise HomeAssistantError(str(err)) from err
        elif data := call.data.get(ATTR_RECIPE):
            recipe = from_schema_org(data, language=client.language)
        else:
            raise HomeAssistantError("Provide either 'url' or 'recipe'")

        response = {
            "title": recipe.title,
            "steps": [
                {"title": s.title, "setting": s.setting.describe(recipe.language) if s.setting else None}
                for s in recipe.steps
            ],
            "warnings": recipe.warnings,
        }
        if call.data[ATTR_DRY_RUN]:
            response["preview"] = recipe.preview()
            return response

        try:
            if rid := call.data.get(ATTR_RECIPE_ID):
                existing = await client.get_own_recipe(rid)
                result = await client.update_recipe(rid, build_payload(recipe, existing=existing))
            else:
                # Neue Rezepte als Entwurf: "Privat" verlangt ein Rezeptbild.
                result = await client.create_recipe(build_payload(recipe, status=STATUS_DRAFT))
        except McApiError as err:
            raise HomeAssistantError(f"Monsieur Cuisine: {err}") from err

        response.update(recipe_id=result.get("id"), status=result.get("status"))
        hass.bus.async_fire(EVENT_RECIPE_SENT, {"recipe_id": result.get("id"), "title": recipe.title})
        await account["coordinator"].async_request_refresh()
        return response

    hass.services.async_register(DOMAIN, SERVICE_SEND_RECIPE, send_recipe, schema=SEND_SCHEMA,
                                 supports_response=SupportsResponse.OPTIONAL)
