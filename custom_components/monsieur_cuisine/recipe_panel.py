"""Authenticated account discovery, private recipe search and reviewed draft creation."""
import asyncio
from datetime import timedelta
from homeassistant.util import dt as dt_util
from time import monotonic
from uuid import uuid4

import aiohttp
import voluptuous as vol
from homeassistant.auth.permissions.const import POLICY_CONTROL, POLICY_READ
from homeassistant.components import websocket_api
from homeassistant.exceptions import HomeAssistantError, Unauthorized
from homeassistant.helpers import area_registry as ar, device_registry as dr, entity_registry as er
from homeassistant.helpers.storage import Store

from .const import CONF_COMPANION_APP_ID, CONF_REGION, CONF_SMART_PAIRINGS, DOMAIN, LIVE_MODEL, SERVICE_SEND_RECIPE

from .mcbridge.account import aisle, search_key, shopping_groups, planner_windows
from .mcbridge.client import McApiError

COMMAND = f"{DOMAIN}/recipes"


def account_allowed(hass, user, entry_id, policy):
    if not user:
        return False
    if user.is_admin:
        return True
    entity = er.async_get(hass).async_get_entity_id("sensor", DOMAIN, f"{entry_id}_own_recipes")
    return bool(entity and user.permissions.check_entity(entity, policy))


def _devices(hass, user, entry, runtime):
    entry_id = entry.entry_id
    entities = er.async_get(hass)
    result = []
    for did, info in runtime["coordinator"].data["devices"].items():
        if info.get("modelName") != LIVE_MODEL:
            continue
        device = dr.async_get(hass).async_get_device(identifiers={(DOMAIN, did)})
        if not device:
            continue
        sensor = entities.async_get_entity_id("sensor", DOMAIN, f"{did}_recipe_request")
        kitchen = entities.async_get_entity_id("sensor", DOMAIN, f"{did}_kitchen_status")
        diagnostic = entities.async_get_entity_id("binary_sensor", DOMAIN, f"{did}_cloud_connection")
        if not user.is_admin:
            if diagnostic and not user.permissions.check_entity(diagnostic, POLICY_READ):
                diagnostic = None
            if sensor and not user.permissions.check_entity(sensor, POLICY_READ):
                sensor = None
            if kitchen and not user.permissions.check_entity(kitchen, POLICY_READ):
                kitchen = None
        if not (sensor or kitchen):
            continue
        control = user.is_admin or any(
            e.config_entry_id == entry_id and user.permissions.check_entity(e.entity_id, POLICY_CONTROL)
            for e in er.async_entries_for_device(entities, device.id)
        )
        name = device.name_by_user or device.name or "Monsieur Cuisine Smart"
        if device.area_id and (area := ar.async_get(hass).async_get_area(device.area_id)):
            name = f"{name} · {area.name}"
        pairing = entry.data.get(CONF_SMART_PAIRINGS, {}).get(did, {})
        paired = bool(pairing.get("token") and pairing.get("companion_id") == entry.data.get(CONF_COMPANION_APP_ID))
        result.append({"id": device.id, "name": name, "paired": paired, "sensor": sensor, "kitchen": kitchen,
                       "diagnostic": diagnostic, "control": control})
    return result


MAX_OWN_PAGES = 10

def _summary(recipe, source='own'):
    # The private API returns thumbnail.landscapeMedia.url. Catalogue cards
    # can use thumbnail.landscape or a direct thumbnail URL.
    image = None
    for field in ("thumbnail", "detailsImage"):
        candidate = recipe.get(field)
        if isinstance(candidate, dict):
            media = candidate.get("landscapeMedia")
            candidate = media.get("url") if isinstance(media, dict) else candidate.get("landscape")
        if isinstance(candidate, str) and candidate.startswith("https://"):
            image = candidate
            break
    size = recipe.get("servingSize") or next(iter(recipe.get("servingSizes") or []), {})
    return {"source": source, "duration": recipe.get("duration"),
            "serving": size.get("amount") if isinstance(size, dict) else None,
            "unit": size.get("servingUnit") if isinstance(size, dict) else None,
            "id": recipe.get("id"), "title": recipe.get("title") or recipe.get("name"),
            "image": image, "web_url": recipe.get("url"),
            "status": recipe.get("status")}


def _shopping_view(shopping) -> dict:
    """The shopping list as the panel shows it, with a fingerprint of exactly that view.

    Clearing sends the fingerprint back, so it cannot remove lines the person has not seen."""
    import hashlib
    import json
    categories, recipes = shopping_groups(shopping)

    def serialize(groups, with_aisle):
        return [{"name": name,
                 **({} if with_aisle else {"id": next((ref[1] for item in items for ref in item.refs if ref[0] == "r"), None)}),
                 "items": [{"text": item.summary, "done": item.ticked, "uid": item.uid if with_aisle and item.refs else None,
                            **({"aisle": aisle(name, item.summary)} if with_aisle else {})}
                           for item in items]}
                for name, items in groups]
    view = {"categories": serialize(categories, True), "recipes": serialize(recipes, False)}
    view["version"] = hashlib.sha256(json.dumps(view, sort_keys=True).encode()).hexdigest()[:16]
    return view


def _journal(hass, entry_id):
    journals = hass.data.setdefault(f"{DOMAIN}_draft_journals", {})
    if entry_id not in journals:
        journal = Store(hass, 1, f"{DOMAIN}.draft.{entry_id}", private=True, atomic_writes=True)
        journals[entry_id] = (asyncio.Lock(), journal)
    return journals[entry_id]


@websocket_api.websocket_command({
    vol.Required("type"): COMMAND,
    vol.Required("action"): vol.In(("accounts", "language_check", "shopping", "planner", "search", "preview", "save", "recover",
                                     "remove_recipe", "clear")),
    vol.Optional("recipe_item"): int, vol.Optional("version"): str,
    vol.Optional("account"): str, vol.Optional("query", default=""): vol.All(str, vol.Length(max=200)),
    vol.Optional("include_catalog", default=False): bool,
    vol.Optional("page", default=1): vol.All(int, vol.Range(min=1)),
    vol.Optional("private_cover"): dict, vol.Optional("recipe"): dict,
    vol.Optional("url"): str, vol.Optional("token"): str,
})
@websocket_api.async_response
async def panel_command(hass, connection, msg):
    action = msg["action"]
    user = connection.user
    loaded = hass.data.get(DOMAIN, {})
    if action == "accounts":
        accounts = [{"id": entry.entry_id, "name": entry.title, "region": entry.data.get(CONF_REGION),
                     "write": account_allowed(hass, user, entry.entry_id, POLICY_CONTROL),
                     "list": er.async_get(hass).async_get_entity_id("todo", DOMAIN, f"{entry.entry_id}_shopping_list"),
                     "devices": _devices(hass, user, entry, loaded[entry.entry_id])}
                    for entry in hass.config_entries.async_entries(DOMAIN)
                    if entry.entry_id in loaded and account_allowed(hass, user, entry.entry_id, POLICY_READ)]
        connection.send_result(msg["id"], accounts)
        return

    account = msg.get("account")
    if (account not in loaded
            or not any(entry.entry_id == account for entry in hass.config_entries.async_entries(DOMAIN))
            or not account_allowed(hass, user, account, POLICY_READ)):
        raise Unauthorized
    runtime = loaded[account]
    if action in ("remove_recipe", "clear"):
        # Writing the manufacturer list needs control of the account's shopping list entity.
        entity = er.async_get(hass).async_get_entity_id("todo", DOMAIN, f"{account}_shopping_list")
        if not user.is_admin and not (entity and user.permissions.check_entity(entity, POLICY_CONTROL)):
            raise Unauthorized
        client = runtime["client"]
        # Compare with the list as it is now, not with a cache up to two minutes old.
        await runtime["account"].async_refresh()
        current = (runtime["account"].data or {}).get("shopping")
        if current is None:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="shopping_unavailable")
        listed = current.get("shoppingListRecipes") or []
        # Clearing applies only to the list the person saw; a recipe must be on this account's list.
        if (action == "clear" and msg.get("version") != _shopping_view(current)["version"]) or (
                action == "remove_recipe" and (msg.get("recipe_item") is None
                                               or msg["recipe_item"] not in {entry.get("id") for entry in listed})):
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="shopping_list_changed")
        try:
            if action == "clear":
                await client.clear_shopping_list()
            else:
                await client.remove_shopping_recipe(msg["recipe_item"])
        except (McApiError, aiohttp.ClientError, TimeoutError) as err:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="shopping_write_failed") from err
        finally:
            await runtime["account"].async_refresh()
        connection.send_result(msg["id"], {"done": True})
        return
    lock, journal = _journal(hass, account)

    async def send(data):
        return await hass.services.async_call(DOMAIN, SERVICE_SEND_RECIPE,
            {"config_entry_id": account, **data}, blocking=True, return_response=True,
            context=connection.context(msg))

    shopping = None
    if action in ("shopping", "search"):
        can_read_list = user.is_admin
        if not can_read_list:
            entity = er.async_get(hass).async_get_entity_id("todo", DOMAIN, f"{account}_shopping_list")
            can_read_list = entity and user.permissions.check_entity(entity, POLICY_READ)
        if can_read_list:
            shopping = (runtime["account"].data or {}).get("shopping")
    planner = None
    if action in ("planner", "search"):
        can_read_plan = user.is_admin
        if not can_read_plan:
            entity = er.async_get(hass).async_get_entity_id("calendar", DOMAIN, f"{account}_weekly_planner")
            can_read_plan = entity and user.permissions.check_entity(entity, POLICY_READ)
        if can_read_plan:
            planner = (runtime["account"].data or {}).get("planner")
    if action == "language_check":
        if not user.is_admin:
            raise Unauthorized
        result = {}
        day = dt_util.now().date()
        windows = list(planner_windows(day, day + timedelta(days=30), dt_util.DEFAULT_TIME_ZONE))
        for language in ("en-US", "de-DE", "ro-RO"):
            reader = runtime["client"].localized(language)
            own = await reader.list_own_recipes(size=1)
            lists = await reader.get_shopping_list()
            planned = set()
            for start, end in windows:
                batch = await reader.get_weekly_planner(start, end)
                planned.update(row["id"] for row in batch["weeklyPlanner"] if row.get("id") is not None)
            result[language] = {"own_recipes": own["total"], "planner_entries": len(planned),
                                "shopping_recipes": len(lists.get("shoppingListRecipes") or [])}
    elif action == "planner":
        if not can_read_plan:
            raise Unauthorized
        if planner is None:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="planner_unavailable")
        result = sorted([{**_summary(row.get("recipe") or {}, "planner"),
                          "day": str(row["plannedTime"])[:10],
                          "title": (row.get("recipe") or {}).get("name") or ""}
                         for row in planner if row.get("plannedTime")], key=lambda item: item["day"])
    elif action == "shopping":
        if not can_read_list:
            raise Unauthorized
        if shopping is None:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="shopping_unavailable")
        result = _shopping_view(shopping)
    elif action == "search":
        needle = search_key(msg["query"])
        page = msg["page"]
        try:
            data = await runtime["client"].list_own_recipes(query="", page=1 if needle else page, size=30)
            items = [_summary(r) for r in data["recipes"]]
            total = data["total"]
            if needle:
                # Own recipes are filtered locally; read at most ten pages (300 recipes) per search.
                for number in range(2, min((total + 29) // 30, MAX_OWN_PAGES) + 1):
                    batch = await runtime["client"].list_own_recipes(query="", page=number, size=30)
                    items.extend(_summary(r) for r in batch["recipes"])
                    if not batch["recipes"]:
                        break
        except (McApiError, aiohttp.ClientError, TimeoutError) as err:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="recipe_list_unavailable") from err
        if needle:
            for source, entries in (("shopping", (shopping or {}).get("shoppingListRecipes")), ("planner", planner)):
                for entry in entries or []:
                    items.append(_summary(entry.get("recipe") or {}, source))
            matched = {}
            for item in items:
                title = search_key(item["title"] or "")
                if item["id"] and all(word in title for word in needle.split()):
                    existing = matched.setdefault(str(item["id"]), item)
                    for field in ("image", "duration", "serving", "unit", "web_url"):
                        if not existing.get(field):
                            existing[field] = item.get(field)
            ordered = sorted(matched.values(), key=lambda item: (
                search_key(item["title"]) != needle, not search_key(item["title"]).startswith(needle),
                search_key(item["title"]), str(item["id"])))
            total = len(ordered)
            items = ordered[(page - 1) * 30:page * 30]
        has_more = page * 30 < total
        incomplete = []
        if needle and msg.get("include_catalog"):
            client = runtime["client"]
            try:
                favorites = {str(r["id"]): r for r in await client.favorite_recipes() if r.get("id")}
            except (ValueError, McApiError, aiohttp.ClientError, TimeoutError):
                favorites = {}
                incomplete.append("favorite")
            for rid, r in favorites.items():
                fav = _summary(r, "favorite")
                if all(word in search_key(fav["title"] or "") for word in needle.split()):
                    matched.setdefault(rid, fav)
            # Household matches stay together on the first page. Suppress their IDs
            # on every catalogue page, preserving the manufacturer's pagination.
            items = list(matched.values()) if page == 1 else []
            try:
                catalog = await client.search_catalog(msg["query"], page)
                for r in catalog["recipes"]:
                    rid = str(r["id"])
                    kind = {"member": "community", "official": "official"}.get(r.get("source"), "catalog")
                    if rid in matched:
                        matched[rid]["catalog_source"] = kind
                        if not matched[rid].get("web_url"):
                            matched[rid]["web_url"] = r.get("url")
                    else:
                        items.append(_summary(r, kind))
                has_more = page < catalog["totalPage"]
            except (McApiError, aiohttp.ClientError, TimeoutError):
                incomplete.append("catalog")
                has_more = False
            for item in items:
                item["favorite"] = str(item["id"]) in favorites
            total = len(items)
        pending = await journal.async_load()
        review = None
        if pending:
            review = {"title": pending["title"]}
            if msg["query"].strip() == pending["title"].strip() and account_allowed(hass, user, account, POLICY_CONTROL):
                review["token"] = pending["token"]
        result = {"items": items, "total": total,
                  "pending": review, "has_more": has_more, "incomplete": incomplete}
    elif action == "preview":
        source = {"recipe": msg["recipe"]} if "recipe" in msg else {"url": msg["url"]}
        preview = await send({**source, "dry_run": True})
        reviewed = source.get("recipe") or preview["recipe"]
        token = uuid4().hex
        runtime.setdefault("panel_previews", {})[user.id] = (
            token, monotonic(), preview["title"], reviewed)
        result = {"preview": preview["preview"], "token": token, "recipe": reviewed}
    else:
        if not account_allowed(hass, user, account, POLICY_CONTROL):
            raise Unauthorized
        async with lock:
            pending = await journal.async_load()
            if action == "recover":
                if not pending or msg.get("token") != pending["token"]:
                    raise HomeAssistantError(translation_domain=DOMAIN, translation_key="draft_changed")
                await journal.async_remove()
                result = {}
            else:
                preview = runtime.get("panel_previews", {}).get(user.id)
                if (pending or not preview or preview[0] != msg.get("token")
                        or monotonic() - preview[1] > 1800):
                    raise HomeAssistantError(translation_domain=DOMAIN, translation_key="preview_expired")
                del runtime["panel_previews"][user.id]
                # Persist before the POST. A lost reply or restart requires reconciliation.
                marker = {"token": uuid4().hex, "title": preview[2]}
                await journal.async_save(marker)
                if await journal.async_load() != marker:
                    raise HomeAssistantError(translation_domain=DOMAIN, translation_key="draft_journal_unavailable")
                if hass.data.get(DOMAIN, {}).get(account) is not runtime:
                    await journal.async_remove()
                    raise HomeAssistantError(translation_domain=DOMAIN, translation_key="preview_expired")
                cover = {"private_cover": msg["private_cover"]} if "private_cover" in msg else {}
                result = await send({"recipe": preview[3], "dry_run": False, **cover})
                if not result.get("recipe_id"):
                    raise HomeAssistantError(translation_domain=DOMAIN, translation_key="draft_unknown")
                await journal.async_remove()
    connection.send_result(msg["id"], result)


def register_commands(hass):
    websocket_api.async_register_command(hass, panel_command)
