"""Monsieur Cuisine (inoffiziell) – Rezepte aus Home Assistant aufs Gerät.

Inoffizielle Integration, keine Verbindung zu Lidl, SilverCrest oder Tecpal.
"""
from __future__ import annotations

import asyncio
import logging
import time

import aiohttp
import voluptuous as vol

from homeassistant.auth.permissions.const import POLICY_CONTROL
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import ATTR_DEVICE_ID, Platform
from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse
from homeassistant.helpers.typing import ConfigType
from homeassistant.exceptions import HomeAssistantError, Unauthorized
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import (
    ATTR_CONFIG_ENTRY_ID,
    ATTR_CONNECT_IF_NEEDED,
    ATTR_DRY_RUN,
    ATTR_RECIPE,
    ATTR_RECIPE_ID,
    ATTR_URL,
    CLOUD_LANGUAGES,
    CONF_REGION,
    LEGACY_REGION,
    CONF_COMPANION_APP_ID,
    CONF_JWT,
    CONF_SMART_PAIRINGS,
    CONF_USER_ID,
    DATA_ACCOUNT,
    DATA_LIVE,
    DOMAIN,
    EVENT_RECIPE_SENT,
    LIVE_MODEL,
    LIVE_STALE_AFTER,
    SERVICE_OPEN_RECIPE,
    SERVICE_SEND_RECIPE,
    SERVICE_COPY_SHOPPING,
)
from .migration import CURRENT_VERSION, migrate_data
from .coordinator import McAccountCoordinator, McCoordinator, McLiveCoordinator
from .http import ensure_views
from .mcbridge import STATUS_DRAFT, STATUS_PRIVATE, build_payload, from_schema_org
from .mcbridge.cover import jpeg_bytes, saved_as_reviewed
from .mcbridge.sources import find_schema_recipe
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
    from .smart_setup import register_pairing_panel
    await register_pairing_panel(hass)
    return True

SEND_SCHEMA = vol.Schema(
    {
        vol.Exclusive(ATTR_URL, "quelle"): cv.url,
        vol.Exclusive(ATTR_RECIPE, "quelle"): dict,
        vol.Optional("private_cover"): {vol.Required("details"): str, vol.Required("thumbnail"): str,
                                        vol.Required("ai_generated"): bool},
        vol.Optional(ATTR_RECIPE_ID): vol.Coerce(int),
        vol.Optional(ATTR_CONFIG_ENTRY_ID): cv.string,
        vol.Optional(ATTR_DRY_RUN, default=False): cv.boolean,
    }
)

OPEN_SCHEMA = vol.Schema({
    vol.Required(ATTR_RECIPE_ID): vol.All(vol.Coerce(int), vol.Range(min=1)),
    vol.Optional(ATTR_DEVICE_ID): cv.string,
    vol.Optional(ATTR_CONFIG_ENTRY_ID): cv.string,
    vol.Optional(ATTR_CONNECT_IF_NEEDED, default=False): cv.boolean,
})


COPY_SCHEMA = vol.Schema({
    vol.Required("target"): cv.entity_id,
    vol.Optional(ATTR_CONFIG_ENTRY_ID): cv.string,
    vol.Optional("include_staples", default=False): cv.boolean,
    vol.Optional(ATTR_DRY_RUN, default=False): cv.boolean,
})

AISLE_LABELS = {
    "en": {"produce": "Fruit & vegetables", "meat": "Meat & fish", "dairy": "Dairy & eggs", "bakery": "Bread & bakery",
           "pantry": "Pantry", "other": "Other", "staples": "Probably at home"},
    "de": {"produce": "Obst & Gemüse", "meat": "Fleisch & Fisch", "dairy": "Milchprodukte & Eier", "bakery": "Brot & Backwaren",
           "pantry": "Vorrat", "other": "Sonstiges", "staples": "Vermutlich vorhanden"},
}


async def _copy_shopping(hass: HomeAssistant, call: ServiceCall) -> ServiceResponse:
    """Copy the open shopping lines into another to-do list without duplicating them."""
    from homeassistant.auth.permissions.const import POLICY_READ
    from homeassistant.components.todo import TodoListEntityFeature

    entry, account = _loaded_account(hass, call.data.get(ATTR_CONFIG_ENTRY_ID))
    target = call.data["target"]
    if call.context.user_id:
        from .recipe_panel import account_allowed
        user = await hass.auth.async_get_user(call.context.user_id)
        if not account_allowed(hass, user, entry.entry_id, POLICY_READ) or (
                not user.is_admin and not user.permissions.check_entity(target, POLICY_CONTROL)):
            raise Unauthorized(context=call.context)
    # The integration's own list cannot create items or store descriptions, so the feature check refuses it.
    state = hass.states.get(target)
    if state is None or not target.startswith("todo."):
        raise HomeAssistantError(translation_domain=DOMAIN, translation_key="copy_target_invalid")
    needed = (TodoListEntityFeature.CREATE_TODO_ITEM | TodoListEntityFeature.UPDATE_TODO_ITEM
              | TodoListEntityFeature.SET_DESCRIPTION_ON_ITEM)
    if (state.attributes.get("supported_features", 0) & needed) != needed:
        raise HomeAssistantError(translation_domain=DOMAIN, translation_key="copy_target_unsupported")
    # One copy per target list at a time: two parallel runs would both see an item as missing.
    locks = hass.data.setdefault(f"{DOMAIN}_copy_locks", {})
    async with locks.setdefault(target, asyncio.Lock()):
        return await _copy_shopping_locked(hass, call, entry, account, target)


async def _copy_shopping_locked(hass, call, entry, account, target) -> ServiceResponse:
    from .mcbridge.account import shopping_groups
    from .mcbridge.shopping_copy import plan_copy

    shopping = (account["account"].data or {}).get("shopping")
    if shopping is None:
        raise HomeAssistantError(translation_domain=DOMAIN, translation_key="shopping_unavailable")
    categories, _ = shopping_groups(shopping)
    listing = await hass.services.async_call("todo", "get_items", {"entity_id": target},
                                             blocking=True, return_response=True, context=call.context)
    existing = (listing or {}).get(target, {}).get("items", [])
    labels = AISLE_LABELS["de" if (hass.config.language or "").startswith("de") else "en"]
    plan = plan_copy(entry.entry_id, categories, existing, labels, call.data["include_staples"])
    if not call.data[ATTR_DRY_RUN]:
        for item in plan.update:
            await hass.services.async_call("todo", "update_item", {
                "entity_id": target, "item": item["uid"], "rename": item["summary"],
                "description": item["description"], "status": "needs_action"}, blocking=True, context=call.context)
        for item in plan.add:
            await hass.services.async_call("todo", "add_item", {
                "entity_id": target, "item": item["summary"], "description": item["description"]}, blocking=True,
                context=call.context)
    return {"added": len(plan.add), "updated": len(plan.update), "unchanged": plan.unchanged,
            "skipped_staples": plan.skipped_staples, "problems": plan.problems, "dry_run": call.data[ATTR_DRY_RUN]}


MAX_RECIPE_LINES = 300


def _check_recipe_size(data) -> None:
    """Cap ingredient and step counts of foreign recipe data before converting it."""
    if not isinstance(data, dict):
        return
    for field in ("recipeIngredient", "recipeInstructions"):
        value = data.get(field)
        if isinstance(value, list) and len(value) > MAX_RECIPE_LINES:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="recipe_page_too_large")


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
    try:
        await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    except Exception:
        # Do not leave the live stream running for an entry that failed to set up.
        hass.data[DOMAIN].pop(entry.entry_id, None)
        try:
            await live.async_stop()
        except Exception:  # keep the original setup error
            _LOGGER.exception("Stopping the live connection after a failed setup failed")
        raise
    _register_services(hass)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if ok:
        daten = hass.data[DOMAIN].pop(entry.entry_id, None) or {}
        if live := daten.get(DATA_LIVE):
            await live.async_stop()
    return ok


def _loaded_account(hass, requested_id):
    runtime = hass.data.get(DOMAIN, {})
    entries = [entry for entry in hass.config_entries.async_entries(DOMAIN)
               if entry.entry_id in runtime and requested_id in (None, entry.entry_id)]
    if not entries:
        raise HomeAssistantError("No matching Monsieur Cuisine account is loaded")
    if len(entries) > 1:
        raise HomeAssistantError("Select the Monsieur Cuisine account using config_entry_id")
    return entries[0], runtime[entries[0].entry_id]


async def _open_recipe(hass: HomeAssistant, call: ServiceCall) -> ServiceResponse:
    entry, account = _loaded_account(hass, call.data.get(ATTR_CONFIG_ENTRY_ID))
    devices = account["coordinator"].data["devices"]
    eligible = [did for did, device in devices.items() if device.get("modelName") == LIVE_MODEL]
    selected = call.data.get(ATTR_DEVICE_ID)
    if selected is not None:
        device_entry = dr.async_get(hass).async_get(selected)
        eligible = [did for did in eligible if device_entry is not None
                    and (DOMAIN, did) in device_entry.identifiers]
    if len(eligible) != 1:
        raise HomeAssistantError(translation_domain=DOMAIN, translation_key="select_smart")
    device_id = eligible[0]
    if call.context.user_id is not None:
        user = await hass.auth.async_get_user(call.context.user_id)
        if user is None:
            raise Unauthorized(context=call.context)
        if not user.is_admin:
            device_entry = dr.async_get(hass).async_get_device(identifiers={(DOMAIN, device_id)})
            if not device_entry or not any(
                item.config_entry_id == entry.entry_id and user.permissions.check_entity(item.entity_id, POLICY_CONTROL)
                for item in er.async_entries_for_device(er.async_get(hass), device_entry.id)
            ):
                raise Unauthorized(context=call.context)
    pairing = entry.data.get(CONF_SMART_PAIRINGS, {}).get(device_id, {})
    if not pairing.get("token") or pairing.get("companion_id") != entry.data[CONF_COMPANION_APP_ID]:
        raise HomeAssistantError(translation_domain=DOMAIN, translation_key="pair_first")

    client = account["client"]
    rid = call.data[ATTR_RECIPE_ID]
    try:
        recipe = await client.get_recipe_for_display(rid)
        title = recipe.get("name") or recipe.get("title")
        if str(recipe.get("id")) != str(rid) or not isinstance(title, str) or not title.strip():
            raise ValueError
    except (McApiError, aiohttp.ClientError, TimeoutError, ValueError, KeyError, AttributeError):
        raise HomeAssistantError(translation_domain=DOMAIN, translation_key="catalogue_unavailable") from None
    if call.context.user_id and recipe.get("status") == STATUS_PRIVATE:
        from homeassistant.auth.permissions.const import POLICY_READ
        from .recipe_panel import account_allowed
        if not account_allowed(hass, user, entry.entry_id, POLICY_READ):
            raise Unauthorized(context=call.context)
    requests = account[DATA_LIVE].recipe_requests

    def check_pairing() -> None:
        if (hass.data.get(DOMAIN, {}).get(entry.entry_id) is not account
                or entry.data.get(CONF_SMART_PAIRINGS, {}).get(device_id) != pairing):
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="pair_first")

    check_pairing()
    try:
        connection = await requests.ensure_connected(
            device_id, allow_switch=call.data[ATTR_CONNECT_IF_NEEDED],
            fresh_since=time.time() - LIVE_STALE_AFTER.total_seconds(),
            connect=lambda: client.connect_smart(device_id, pairing["token"]),
        )
    except McApiError as err:
        _LOGGER.warning("The Smart connection request was declined: %s, %s", _service_reason(err), err.message)
        raise HomeAssistantError(translation_domain=DOMAIN, translation_key="connect_rejected",
                                 translation_placeholders={"reason": _service_reason(err)}) from None
    except (aiohttp.ClientError, TimeoutError, ValueError, UnicodeError):
        raise HomeAssistantError(translation_domain=DOMAIN, translation_key="connection_unconfirmed") from None
    if connection != "connected":
        raise HomeAssistantError(translation_domain=DOMAIN, translation_key=connection)
    check_pairing()
    try:
        request = requests.begin(device_id, rid, title)
    except ValueError:
        raise HomeAssistantError(translation_domain=DOMAIN, translation_key="await_existing") from None
    try:
        await client.open_recipe(device_id, pairing["token"], rid, title)
    except McApiError as err:
        requests.update(device_id, "request_failed", request)
        _LOGGER.warning("The Smart recipe request was declined: %s, %s", _service_reason(err), err.message)
        raise HomeAssistantError(translation_domain=DOMAIN, translation_key="open_rejected",
                                 translation_placeholders={"reason": _service_reason(err)}) from None
    except (aiohttp.ClientError, TimeoutError, ValueError, UnicodeError):
        requests.update(device_id, "delivery_unknown", request)
        raise HomeAssistantError(translation_domain=DOMAIN, translation_key="delivery_unknown") from None
    response = {"recipe_id": rid, "title": title, "status": request.status, "started": request.started}
    if call.data[ATTR_CONNECT_IF_NEEDED]:
        response["connection"] = "confirmed"
    return response


def _service_reason(err: McApiError) -> str:
    reason = f"HTTP {err.status}"
    if type(err.code) is int:
        reason += f", code {err.code}"
    return reason


def _register_services(hass: HomeAssistant) -> None:
    if not hass.services.has_service(DOMAIN, SERVICE_OPEN_RECIPE):
        async def open_recipe(call: ServiceCall) -> ServiceResponse:
            return await _open_recipe(hass, call)

        hass.services.async_register(DOMAIN, SERVICE_OPEN_RECIPE, open_recipe, schema=OPEN_SCHEMA,
                                     supports_response=SupportsResponse.OPTIONAL)

    if not hass.services.has_service(DOMAIN, SERVICE_COPY_SHOPPING):
        async def copy_shopping(call: ServiceCall) -> ServiceResponse:
            return await _copy_shopping(hass, call)

        hass.services.async_register(DOMAIN, SERVICE_COPY_SHOPPING, copy_shopping, schema=COPY_SCHEMA,
                                     supports_response=SupportsResponse.OPTIONAL)

    if hass.services.has_service(DOMAIN, SERVICE_SEND_RECIPE):
        return

    async def send_recipe(call: ServiceCall) -> ServiceResponse:
        entry, account = _loaded_account(hass, call.data.get(ATTR_CONFIG_ENTRY_ID))
        if call.context.user_id:
            from .recipe_panel import account_allowed
            from homeassistant.auth.permissions.const import POLICY_READ
            user = await hass.auth.async_get_user(call.context.user_id)
            local_preview = call.data[ATTR_DRY_RUN] and not call.data.get(ATTR_URL)
            policy = POLICY_READ if local_preview else POLICY_CONTROL
            if not account_allowed(hass, user, entry.entry_id, policy):
                raise Unauthorized(context=call.context)
        client: McClient = account["client"]

        if url := call.data.get(ATTR_URL):
            from .recipe_fetch import fetch_recipe_page
            html = await fetch_recipe_page(hass, url)
            data = await hass.async_add_executor_job(find_schema_recipe, html)
            if data is None:
                raise HomeAssistantError("No schema.org recipe found" if client.language.startswith("en")
                                         else "Kein schema.org-Rezept gefunden")
        else:
            data = call.data.get(ATTR_RECIPE)
        if not data:
            raise HomeAssistantError("Provide either 'url' or 'recipe'")

        _check_recipe_size(data)
        try:
            recipe = from_schema_org(data, language=client.language)
        except (ValueError, TypeError, KeyError, AttributeError, RecursionError) as err:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="recipe_data_invalid") from err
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
            if url:
                response["recipe"] = data
            return response

        try:
            if cover := call.data.get("private_cover"):
                if call.data.get(ATTR_RECIPE_ID) or not recipe.steps or not any(g.ingredients for g in recipe.groups):
                    raise HomeAssistantError("Private import requires a new recipe with ingredients and steps")
                if recipe.preparation_min < 1 or recipe.ready_in_min < 1:
                    # The manufacturer refuses a private recipe without both times. Stop before uploading images.
                    raise HomeAssistantError(translation_domain=DOMAIN, translation_key="recipe_times_required")
                payload = build_payload(recipe, status=STATUS_PRIVATE)
                images = {key: jpeg_bytes(cover[key]) for key in ("details", "thumbnail")}
                for role, field in (("details", "detailsImage"), ("thumbnail", "thumbnail")):
                    media_id = await client.upload_cover(images[role], role)
                    payload[field] = {"landscapeMediaId": media_id, "portraitMediaId": None,
                                      "portraitIsAiGenerated": cover["ai_generated"],
                                      "landscapeIsAiGenerated": cover["ai_generated"]}
                result = await client.create_recipe(payload)
                stored = await client.get_own_recipe(result["id"])
                if stored.get("status") != STATUS_PRIVATE:
                    # The service keeps a new recipe as a draft. Its own editor then saves
                    # the same recipe once more as private (observed on 30 November 2026).
                    final = build_payload(recipe, status=STATUS_PRIVATE, existing=stored)
                    final.update({field: payload[field] for field in ("detailsImage", "thumbnail")})
                    await client.update_recipe(result["id"], final)
                    stored = await client.get_own_recipe(result["id"])
                if not saved_as_reviewed(stored, payload):
                    raise HomeAssistantError("Private recipe verification incomplete. Check My Recipes.")
                result = stored
            elif rid := call.data.get(ATTR_RECIPE_ID):
                existing = await client.get_own_recipe(rid)
                result = await client.update_recipe(rid, build_payload(recipe, existing=existing))
            else:
                # Neue Rezepte als Entwurf: "Privat" verlangt ein Rezeptbild.
                result = await client.create_recipe(build_payload(recipe, status=STATUS_DRAFT))
        except McApiError as err:
            raise HomeAssistantError(f"Monsieur Cuisine: {err}") from err
        except (ValueError, aiohttp.ClientError, TimeoutError) as err:
            # A cover that is no valid JPEG or a lost upload: say so instead of a raw traceback.
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="recipe_save_failed") from err

        response.update(recipe_id=result.get("id"), status=result.get("status"))
        hass.bus.async_fire(EVENT_RECIPE_SENT, {"recipe_id": result.get("id"), "title": recipe.title})
        await account["coordinator"].async_request_refresh()
        return response

    hass.services.async_register(DOMAIN, SERVICE_SEND_RECIPE, send_recipe, schema=SEND_SCHEMA,
                                 supports_response=SupportsResponse.OPTIONAL)
