"""Run separately from the stubbed unit suite, with Home Assistant Core installed."""
import asyncio
import base64
import json
import sys
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from types import MappingProxyType
from unittest import IsolatedAsyncioTestCase, main
from unittest.mock import AsyncMock, Mock, patch
from zoneinfo import ZoneInfo

from aiohttp import ClientSession, web
from aiohttp.test_utils import TestServer
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from custom_components.monsieur_cuisine import async_setup_entry
from custom_components.monsieur_cuisine.calendar import McWeeklyPlanner
from custom_components.monsieur_cuisine.const import (
    CONF_SMART_PAIRINGS, DATA_ACCOUNT, DATA_LIVE, DOMAIN, PAIR_QR_FIELD, SERVICE_OPEN_RECIPE, SERVICE_SEND_RECIPE,
)
from custom_components.monsieur_cuisine.mcbridge.grpcstatus import DeviceStatus
from custom_components.monsieur_cuisine.smart_setup import SmartOptionsFlow
from custom_components.monsieur_cuisine.mcbridge import client as client_module
from custom_components.monsieur_cuisine.mcbridge.status import DeviceLiveStatus
from custom_components.monsieur_cuisine.sensor import McLiveMode
from custom_components.monsieur_cuisine.todo import McShoppingList


class CyprusAccount(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        temp = self.enterContext(TemporaryDirectory())
        self.hass = HomeAssistant(temp)
        old_zone = dt_util.DEFAULT_TIME_ZONE
        dt_util.set_default_time_zone(ZoneInfo("Asia/Nicosia"))
        self.addCleanup(dt_util.set_default_time_zone, old_zone)
        self.entry = ConfigEntry(domain=DOMAIN, title="CY fixture", source="user", unique_id="test",
                                 state=ConfigEntryState.SETUP_IN_PROGRESS,
                                 data={"region": "CY", "jwt": "fixture", "companion_app_id": "fixture"},
                                 options={}, version=2, minor_version=1,
                                 discovery_keys=MappingProxyType({}), subentries_data=[])

        self.requests = []
        self.list_writes = []
        self.shopping = {
            "shoppingListRecipes": [{"id": 41, "recipe": {"ingredients": [
                {"id": 7, "amount": "½", "unit": "cup", "name": "peas", "isTicked": False}]}}],
            "shoppingListCustomItems": [{"id": 9, "name": "lemons", "amount": 2, "isTicked": True}],
        }
        self.planner = {"weeklyPlanner": [
            {"id": 1, "plannedTime": "2026-10-24 00:00:00", "recipe": {"name": "Pasta"}},
            {"id": 2, "plannedTime": "2026-10-25 00:00:00", "recipe": {"name": "Pea soup", "duration": 30}},
        ]}
        self.page_recipe_title = "Soup"
        self.writes = []
        self.devices = []
        self.device_calls = []
        self.device_http_status = 200
        self.connect_reply = None
        self.catalogue_error = (409, 40002)
        self.private_recipe = {"id": 18, "translationId": 918, "title": "Fixture potato soup",
                               "status": "private-publish", "languageLocale": "en-US"}

        async def handle(request):
            self.requests.append((request.method, request.path, request.headers.get("Accept-Language")))
            if request.path == "/hop":
                raise web.HTTPFound("http://10.0.0.1/secret")
            if request.path == "/soup":
                recipe = {"@type": "Recipe", "name": self.page_recipe_title, "recipeInstructions": "Mix for 30 seconds on speed 5."}
                return web.Response(text='<script type="application/ld+json">' + json.dumps(recipe) + '</script>',
                                    content_type="text/html")
            if request.path.endswith("/devices"):
                data = {"devices": self.devices}
            elif request.path == "/iot/v1/sendCommand":
                body = await request.json()
                token = request.headers.get("X-Command-Token")
                self.device_calls.append((body, token))
                if self.device_http_status != 200:
                    return web.json_response({"code": 1}, status=self.device_http_status)
                if body["Command"] == "PAIR":
                    data = {"DeviceId": "test-smart", "IotCommandToken": "fixture-device-token"}
                elif body["Command"] == "CONNECT":
                    if body != {"Command": "CONNECT", "command": "CONNECT", "DeviceId": "test-smart",
                                "CompanionAppId": "fixture", "CompanionAppName": "ha-monsieur-cuisine",
                                "timestamp": 0, "user_id": 0} or token != "fixture-device-token":
                        return web.json_response({"code": 422}, status=400)
                    if self.connect_reply is not None:
                        # Timestamp the simulated device response when the device receives CONNECT.
                        self.connect_reply.event_timestamp = int(datetime.now(UTC).timestamp())
                        self.runtime[DATA_LIVE]._verarbeiten(self.connect_reply)
                    data = "OK"
                else:
                    # The companion serialises ExecuteInfo to text before Retrofit
                    # serialises the outer request. Reject a nested JSON object.
                    execution = body.get("ExecuteInfo")
                    if not isinstance(execution, str):
                        return web.json_response({"code": 422}, status=400)
                    execution = json.loads(execution)
                    if execution.get("command") != 2 or not isinstance(execution.get("data"), str):
                        return web.json_response({"code": 422}, status=400)
                    data = "OK"
            elif request.path == "/api/v2/bookmarks/recipe/details/page/1/size/12":
                # As observed on 30 November 2026: the website route fails for this client.
                return web.json_response({"message": "An unexpected error occurred"}, status=500)
            elif request.path == "/api/v2/bookmarks/details/page/1/size/12":
                data = {"recipes":[{"id":17,"name":"Green soup"}], "totalPage":1}
            elif request.path == "/api/v1/recipes/search/page/1/size/30":
                data = {"recipes":[{"id":17,"source":"member","name":"Green soup"},
                                   {"id":88,"source":"official","name":"Pea soup"}], "totalPage":1}
            elif request.path == "/api/v2/recipes/17":
                data = {"recipe": {"id": 17, "name": "Fixture recipe"}}
            elif request.path == "/api/v2/recipes/18":
                status, code = self.catalogue_error
                return web.json_response({"code": code}, status=status)
            elif request.path == "/api/v3/auth/user/recipes/18":
                if self.private_recipe is None:
                    return web.json_response({"code": 403}, status=403)
                data = {"recipe": self.private_recipe}
            elif request.path == "/api/v3/auth/user/recipes/123":
                if request.method == "PUT":
                    self.writes.append(await request.json())
                    self.stored_status = self.writes[-1]["status"]
                # Like the service, keep a new recipe as a draft until it is saved again.
                data = {"recipe": {**self.writes[-1], "id": 123, "status": self.stored_status}}
            elif "/shoppingList/" in request.path and request.method in ("PATCH", "DELETE"):
                # Companion app routes: tick a recipe row or a free item, delete a free item or a recipe.
                parts = request.path.split("/shoppingList/")[1].split("/")
                body = await request.json() if request.method == "PATCH" else None
                self.list_writes.append((request.method, "/".join(parts), body))
                if parts[0] == "recipes" and request.method == "PATCH":
                    for entry in self.shopping["shoppingListRecipes"]:
                        for row in entry["recipe"]["ingredients"]:
                            if entry.get("id") == int(parts[1]) and row["id"] == int(parts[3]):
                                row["isTicked"] = body["isTicked"]
                elif parts[0] == "recipes":
                    self.shopping["shoppingListRecipes"] = [e for e in self.shopping["shoppingListRecipes"] if e.get("id") != int(parts[1])]
                elif request.method == "PATCH":
                    for item in self.shopping["shoppingListCustomItems"]:
                        if item["id"] == int(parts[1]):
                            item["isTicked"] = body["isTicked"]
                else:
                    self.shopping["shoppingListCustomItems"] = [i for i in self.shopping["shoppingListCustomItems"] if i["id"] != int(parts[1])]
                data = None
            elif request.path.endswith("/shoppingList"):
                if request.method == "DELETE":
                    self.list_writes.append(("DELETE", "all", None))
                    self.shopping = {"shoppingListRecipes": [], "shoppingListCustomItems": []}
                data = self.shopping
            elif "/weeklyPlanner/detail/" in request.path:
                data = self.planner
            elif request.path.rstrip("/").endswith("/recipes"):
                if request.method == "POST":
                    self.writes.append(await request.json())
                    self.stored_status = "draft"
                    data = {"recipe": {"id": 123, "status": "draft"}}
                else:
                    data = {"recipes": [], "total": 0}
            else:
                raise web.HTTPNotFound()
            return web.json_response({"code": 0, "data": data})

        app = web.Application()
        app.router.add_route("*", "/{path:.*}", handle)
        self.server = await self.enterAsyncContext(TestServer(app))
        self.session = await self.enterAsyncContext(ClientSession())
        self.enterContext(patch.object(client_module, "API_BASE", str(self.server.make_url("")).rstrip("/")))
        # The fixture web server runs on loopback: allow exactly that address, judge all others for real.
        from custom_components.monsieur_cuisine import recipe_fetch
        self.address_allowed = recipe_fetch.address_allowed
        self.enterContext(patch.object(recipe_fetch, "address_allowed",
                                       lambda host: host == "127.0.0.1" or self.address_allowed(host)))
        self.enterContext(patch.object(client_module, "MIN_INTERVAL_S", 0))
        prefix = "custom_components.monsieur_cuisine"
        self.enterContext(patch(prefix + ".async_get_clientsession", return_value=self.session))
        self.enterContext(patch(prefix + ".McLiveCoordinator.async_start"))  # no physical appliance
        self.hass.config_entries = Mock()
        self.hass.config_entries.async_entries.return_value = [self.entry]
        self.hass.config_entries.async_forward_entry_setups = AsyncMock()
        self.hass.data[DOMAIN] = {"view_registered": True}
        await async_setup_entry(self.hass, self.entry)
        self.runtime = self.hass.data[DOMAIN][self.entry.entry_id]

    async def test_real_options_flow_and_recipe_service_require_pairing_and_local_reply(self):
        self.devices = [{"id": "test-smart", "modelName": "MC3.0"}]
        await self.runtime["coordinator"].async_refresh()
        service = self.hass.services.async_call
        with self.assertRaises(HomeAssistantError):
            await service(DOMAIN, SERVICE_OPEN_RECIPE, {"recipe_id": 17}, blocking=True)
        self.assertFalse(self.device_calls)

        flow = SmartOptionsFlow(self.entry)
        flow.hass = self.hass
        flow.handler = self.entry.entry_id
        form = await flow.async_step_init()
        self.assertIn("flow_id=", form["description_placeholders"]["scan_link"])
        code = {"deviceID": "another-device", "aesKey": base64.b64encode(bytes(range(16))).decode(),
                "iv": base64.b64encode(bytes(16)).decode(), "cipherText": "fixture-display-record"}
        invalid = await flow.async_step_init({PAIR_QR_FIELD: json.dumps(code)})
        self.assertTrue(invalid["errors"])
        self.assertFalse(self.device_calls)
        code["deviceID"] = "test-smart"
        paired = await flow.async_step_init({PAIR_QR_FIELD: json.dumps(code)})
        self.assertEqual(paired["type"], "create_entry")
        private_data = self.hass.config_entries.async_update_entry.call_args.kwargs["data"]
        self.assertEqual(private_data[CONF_SMART_PAIRINGS]["test-smart"]["companion_id"], "fixture")
        self.assertNotIn("fixture-display-record", str(private_data))
        self.assertNotIn("fixture-device-token", str(paired))
        object.__setattr__(self.entry, "data", MappingProxyType(private_data))

        self.runtime[DATA_LIVE]._verarbeiten(DeviceStatus(
            device_id="test-smart", app_connecting_id="fixture", iot_connection_status="CONNECT",
            event_timestamp=int(datetime.now(UTC).timestamp()),
        ))
        result = await service(DOMAIN, SERVICE_OPEN_RECIPE, {"recipe_id": 17}, blocking=True, return_response=True)
        self.assertEqual(result.pop("started"), self.runtime[DATA_LIVE].recipe_requests.by_device["test-smart"].started)
        self.assertEqual(result, {"recipe_id": 17, "title": "Fixture recipe", "status": "awaiting_confirmation"})
        with self.assertRaises(HomeAssistantError):
            await service(DOMAIN, SERVICE_OPEN_RECIPE, {"recipe_id": 17}, blocking=True)
        self.assertEqual(len(self.device_calls), 2)
        pair, send = self.device_calls
        self.assertIsNone(pair[1])
        self.assertEqual(pair[0]["PairingRecord"], code["cipherText"])
        self.assertEqual(send[1], "fixture-device-token")
        self.assertEqual(send[0]["DeviceId"], "test-smart")
        self.assertIsInstance(send[0]["ExecuteInfo"], str)
        execution = json.loads(send[0]["ExecuteInfo"])
        self.assertEqual(execution["command"], 2)
        self.assertEqual(json.loads(execution["data"]),
                         {"RecipeId": 17, "RecipeName": "Fixture recipe", "language": "en-US"})
        live = self.runtime[DATA_LIVE]
        live._verarbeiten(DeviceStatus(device_id="test-smart", app_connecting_id="fixture",
                                       event_timestamp=int(datetime.now(UTC).timestamp()),
                                       extra_info='{"command":2,"isAllowed":true,"recipeID":17}'))
        self.assertEqual(live.recipe_requests.by_device["test-smart"].status, "accepted")

        self.device_http_status = 401
        with self.assertRaises(HomeAssistantError) as rejected:
            await service(DOMAIN, SERVICE_OPEN_RECIPE, {"recipe_id": 17}, blocking=True)
        self.assertEqual(rejected.exception.translation_placeholders, {"reason": "HTTP 401, code 1"})
        self.assertEqual(len(self.device_calls), 3)
        self.assertEqual(live.recipe_requests.by_device["test-smart"].status, "request_failed")
        self.device_http_status = 504
        with self.assertRaises(HomeAssistantError):
            await service(DOMAIN, SERVICE_OPEN_RECIPE, {"recipe_id": 17}, blocking=True)
        with self.assertRaises(HomeAssistantError):
            await service(DOMAIN, SERVICE_OPEN_RECIPE, {"recipe_id": 17}, blocking=True)
        self.assertEqual(len(self.device_calls), 4)
        self.assertEqual(live.recipe_requests.by_device["test-smart"].status, "delivery_unknown")
        live.recipe_requests.close()

    async def test_open_private_recipe_uses_its_owner_and_its_original_id(self):
        self.devices = [{"id": "test-smart", "modelName": "MC3.0"}]
        await self.runtime["coordinator"].async_refresh()
        data = {**self.entry.data, CONF_SMART_PAIRINGS: {
            "test-smart": {"companion_id": "fixture", "token": "fixture-device-token"}}}
        object.__setattr__(self.entry, "data", MappingProxyType(data))
        service = self.hass.services.async_call
        params = {"recipe_id": 18, "connect_if_needed": True}
        saved_recipe = self.private_recipe
        owner_path = "/api/v3/auth/user/recipes/18"

        for error in [(403, 40002), (409, 99999), (503, 40002)]:
            with self.subTest(catalogue_error=error):
                self.catalogue_error = error
                self.requests.clear()
                with self.assertRaises(HomeAssistantError) as failed:
                    await service(DOMAIN, SERVICE_OPEN_RECIPE, params, blocking=True)
                self.assertEqual(failed.exception.translation_key, "catalogue_unavailable")
                self.assertNotIn(owner_path, [path for _, path, _ in self.requests])
                self.assertEqual(self.device_calls, [])

        self.catalogue_error = (409, 40002)
        for record in [None, {**saved_recipe, "status": "draft"}, {**saved_recipe, "id": 19}]:
            with self.subTest(record=record):
                self.private_recipe = record
                self.requests.clear()
                with self.assertRaises(HomeAssistantError) as failed:
                    await service(DOMAIN, SERVICE_OPEN_RECIPE, params, blocking=True)
                self.assertEqual(failed.exception.translation_key, "catalogue_unavailable")
                self.assertIn(("GET", owner_path, "en-US"), self.requests)
                self.assertEqual(self.device_calls, [])

        self.private_recipe = saved_recipe
        live = self.runtime[DATA_LIVE]
        self.addCleanup(live.recipe_requests.close)
        live._verarbeiten(DeviceStatus(device_id="test-smart", app_connecting_id="fixture",
                                       iot_connection_status="CONNECT", event_timestamp=int(datetime.now(UTC).timestamp())))
        self.requests.clear()
        result = await service(DOMAIN, SERVICE_OPEN_RECIPE, params, blocking=True, return_response=True)
        self.assertEqual([path for _, path, _ in self.requests],
                         ["/api/v2/recipes/18", owner_path, "/iot/v1/sendCommand"])
        self.assertEqual(result["status"], "awaiting_confirmation")
        self.assertEqual(result["recipe_id"], 18)
        self.assertEqual(len(self.device_calls), 1)
        command = json.loads(self.device_calls[0][0]["ExecuteInfo"])
        self.assertEqual(json.loads(command["data"]),
                         {"RecipeId": 18, "RecipeName": "Fixture potato soup", "language": "en-US"})
        live._verarbeiten(DeviceStatus(device_id="test-smart", app_connecting_id="fixture",
                                       event_timestamp=int(datetime.now(UTC).timestamp()),
                                       extra_info='{"command":2,"isAllowed":true,"recipeID":18}'))
        self.assertEqual(live.recipe_requests.by_device["test-smart"].status, "accepted")

    async def test_switch_requires_consent_and_a_matching_device_confirmation(self):
        self.devices = [{"id": "test-smart", "modelName": "MC3.0"}]
        await self.runtime["coordinator"].async_refresh()
        data = {**self.entry.data, CONF_SMART_PAIRINGS: {
            "test-smart": {"companion_id": "fixture", "token": "fixture-device-token"}}}
        object.__setattr__(self.entry, "data", MappingProxyType(data))
        service = self.hass.services.async_call
        recipe = {"recipe_id": 17}
        with self.assertRaises(HomeAssistantError) as required:
            await service(DOMAIN, SERVICE_OPEN_RECIPE, recipe, blocking=True)
        self.assertEqual(required.exception.translation_key, "connection_required")
        self.assertEqual(self.device_calls, [])

        switch = {**recipe, "connect_if_needed": True}
        self.connect_reply = DeviceStatus(device_id="test-smart", app_connecting_id="phone",
                                          iot_connection_status="CONNECT",
                                          event_timestamp=int(datetime.now(UTC).timestamp()))
        tracker_module = "custom_components.monsieur_cuisine.mcbridge.recipe_requests"
        with patch(tracker_module + ".CONNECT_WINDOW_SECONDS", 0.02), self.assertRaises(HomeAssistantError) as silent:
            await service(DOMAIN, SERVICE_OPEN_RECIPE, switch, blocking=True)
        self.assertEqual(silent.exception.translation_key, "connection_unconfirmed")
        self.assertEqual([body["Command"] for body, _ in self.device_calls], ["CONNECT"])

        self.connect_reply.app_connecting_id = "fixture"
        result = await service(DOMAIN, SERVICE_OPEN_RECIPE, switch, blocking=True, return_response=True)
        self.assertEqual(result["connection"], "confirmed")
        self.assertEqual(result["status"], "awaiting_confirmation")
        self.assertEqual([body["Command"] for body, _ in self.device_calls], ["CONNECT", "CONNECT", "EXECUTE"])
        self.runtime[DATA_LIVE].recipe_requests.close()

    async def test_kitchen_entities_publish_freshness_without_new_frames(self):
        from custom_components.monsieur_cuisine.binary_sensor import McCloudConnection
        from custom_components.monsieur_cuisine.sensor import McKitchenStatus

        self.devices = [{"id": "smart", "modelName": "MC3.0", "iotConnectionStatus": "DISCONNECT"}]
        poll = self.runtime["coordinator"]
        await poll.async_refresh()
        live = self.runtime[DATA_LIVE]
        kitchen = McKitchenStatus(live, "smart")
        other = McKitchenStatus(live, "other")
        connection = McCloudConnection(poll, "smart", live)
        updates = []
        unsubscribe = live.async_add_listener(lambda: updates.append(kitchen.available))
        self.addCleanup(unsubscribe)
        self.addAsyncCleanup(live.async_stop)
        with patch("custom_components.monsieur_cuisine.coordinator.LIVE_STALE_AFTER",
                   timedelta(milliseconds=20)):
            live._verarbeiten(DeviceStatus(device_id="smart", extra_info=json.dumps({
                "commandType": "running", "remainingTime": 20000, "isUpwardTimer": False})))
            self.assertEqual(kitchen.extra_state_attributes["remaining_seconds"], 20)
            self.assertFalse(other.available)
            self.assertTrue(connection.is_on)
            live._verarbeiten(DeviceStatus(device_id="smart", extra_info=json.dumps({
                "commandType": "step_done", "remainingTime": 20000, "isUpwardTimer": False})))
            self.assertEqual(kitchen.native_value, "step_done")
            self.assertNotIn("remaining_seconds", kitchen.extra_state_attributes)
            await asyncio.sleep(.05)
        self.assertEqual(updates, [True, True, False])
        self.assertIsNone(connection.is_on)
        self.assertIsNotNone(connection.extra_state_attributes["last_usable_at"])

    async def test_notification_blueprint_native_inputs(self):
        from homeassistant.components.automation.config import AUTOMATION_BLUEPRINT_SCHEMA
        from homeassistant.components.blueprint.models import Blueprint, BlueprintInputs
        from homeassistant.util.yaml import load_yaml

        path = Path(__file__).resolve().parents[1] / "blueprints/automation/monsieur_cuisine/koch_benachrichtigung.yaml"
        raw = await self.hass.async_add_executor_job(load_yaml, str(path))
        blueprint = Blueprint(raw, schema=AUTOMATION_BLUEPRINT_SCHEMA, expected_domain="automation")
        inputs = BlueprintInputs(blueprint, {"use_blueprint": {"input": {
            "kochzustand": "sensor.cook_state", "dienst": "notify.test"}}})
        inputs.validate()
        config = inputs.async_substitute()
        self.assertEqual(config["variables"]["v_language"], "auto")
        self.assertEqual(config["triggers"][0]["entity_id"], "sensor.cook_state")

    async def test_english_mode_display_preserves_legacy_state_keys(self):
        live = self.runtime[DATA_LIVE]
        live.data["fixture"] = DeviceLiveStatus(device_mode="dämpfen")
        english = McLiveMode(live, "fixture", english=True)
        self.assertEqual(english.native_value, "steam")
        self.assertEqual(McLiveMode(live, "fixture").native_value, "dämpfen")
        file = Path(__file__).resolve().parents[1] / "custom_components/monsieur_cuisine/translations/en.json"
        labels = json.loads(file.read_text())["entity"]["sensor"]["device_mode"]["state"]
        self.assertEqual(set(english.options), set(labels))
        self.assertEqual(labels[english.native_value], "Steam")

    async def test_shopping_calendar_locale_and_local_days(self):
        account = self.runtime[DATA_ACCOUNT]
        client = self.runtime["client"]
        todo = McShoppingList(account, self.entry.entry_id)
        calendar = McWeeklyPlanner(account, client, self.entry.entry_id)
        self.assertTrue(todo.available and calendar.available)
        self.assertEqual([(item.summary, item.status.value) for item in todo.todo_items],
                         [("½ cup peas", "needs_action"), ("2 lemons", "completed")])
        # October 25 has 25 hours in Cyprus. October 24 21:00 UTC is local midnight.
        start = datetime(2026, 10, 24, 21, tzinfo=UTC)
        end = datetime(2026, 10, 25, 22, tzinfo=UTC)
        events = await calendar.async_get_events(self.hass, start, end)
        self.assertEqual([(e.summary, e.start, e.end, e.description) for e in events],
                         [("Pea soup", date(2026, 10, 25), date(2026, 10, 26), "Duration: 30 min")])
        self.assertEqual(len(await calendar.async_get_events(self.hass, start + timedelta(hours=6), end)), 1)
        self.assertTrue(all(lang == "en-US" for _, _, lang in self.requests))
        self.assertEqual(self.requests[-1][1],
                         f"/api/v1/users/weeklyPlanner/detail/{int(start.timestamp())}/{int(end.timestamp())}")
        events = await calendar.async_get_events(self.hass, start, end + timedelta(days=40))
        self.assertEqual([event.summary for event in events], ["Pea soup"])
        first, second = [tuple(map(int, path.rsplit("/", 2)[1:])) for _, path, _ in self.requests[-2:]]
        self.assertEqual(first[1], second[0])
        self.assertLessEqual(first[1] - first[0], 30 * 86400)

        self.planner = {"unexpected": []}
        await account.async_refresh()
        self.assertTrue(todo.available)
        self.assertFalse(calendar.available)
        with self.assertRaises(HomeAssistantError):
            await calendar.async_get_events(self.hass, start, end)
        self.planner = {"weeklyPlanner": []}
        self.shopping = {"unknown": []}
        await account.async_refresh()
        self.assertFalse(todo.available)
        self.assertTrue(calendar.available)
        self.shopping = {"shoppingListRecipes": [], "shoppingListCustomItems": []}
        await account.async_refresh()
        self.assertTrue(todo.available)
        self.assertEqual(todo.todo_items, [])

    async def test_private_import_verifies_image_ingredients_and_steps(self):
        image = base64.b64encode(bytes.fromhex("ffd8ffe0ffd9")).decode()
        cover = {"details":image, "thumbnail":image, "ai_generated":True}
        fields = {"recipe":{"name":"Peas", "recipeIngredient":["100 g peas"],
                            "recipeInstructions":"Add peas."}, "private_cover":cover}
        with patch.object(self.runtime["client"], "upload_cover", AsyncMock(side_effect=[20,21])) as upload:
            # The manufacturer refuses a private recipe without both times. Nothing is uploaded or written.
            for times in ({}, {"totalTime": "PT20M"}, {"prepTime": "PT5M"}):
                with self.subTest(times=times), self.assertRaises(HomeAssistantError) as refused:
                    await self.hass.services.async_call(
                        DOMAIN, SERVICE_SEND_RECIPE, {**fields, "recipe": {**fields["recipe"], **times}},
                        blocking=True, return_response=True)
                self.assertEqual(str(refused.exception), "recipe_times_required")
            upload.assert_not_called()
            self.assertEqual(self.writes, [])
            fields["recipe"].update(prepTime="PT5M", totalTime="PT20M")
            result = await self.hass.services.async_call(DOMAIN, SERVICE_SEND_RECIPE, fields,
                                                         blocking=True, return_response=True)
        self.assertEqual(result["status"], "private-publish")
        self.assertEqual(self.writes[0]["servingSizes"][0]["preparationTime"], 5)
        self.assertEqual(self.writes[0]["servingSizes"][0]["readyInTime"], 20)
        self.assertEqual(self.writes[0]["thumbnail"]["landscapeMediaId"], 21)
        # One create, then one private save of the same recipe with both images kept.
        self.assertEqual([path for method, path, _ in self.requests if method in ("POST", "PUT")],
                         ["/api/v3/auth/user/recipes/", "/api/v3/auth/user/recipes/123"])
        self.assertEqual(len(self.writes), 2)
        self.assertEqual(self.writes[1]["status"], "private-publish")
        for field in ("thumbnail", "detailsImage"):
            self.assertEqual(self.writes[1][field], self.writes[0][field])

    async def test_panel_frozen_preview_and_recovery_after_lost_reply(self):
        from inspect import unwrap
        from homeassistant.core import Context
        from custom_components.monsieur_cuisine.recipe_panel import panel_command

        connection = Mock()
        connection.user = Mock(is_admin=True, id="panel-user")
        connection.context.return_value = Context(user_id=connection.user.id)
        self.hass.auth = Mock()
        self.hass.auth.async_get_user = AsyncMock(return_value=connection.user)
        self.runtime["coordinator"].async_request_refresh = AsyncMock()

        async def command(action, **values):
            await unwrap(panel_command)(self.hass, connection, {
                "id": 1, "account": self.entry.entry_id, "query": "", "page": 1,
                "action": action, **values})
            return connection.send_result.call_args.args[1]

        shopping = self.runtime[DATA_ACCOUNT].data["shopping"]
        shopping["shoppingListRecipes"][0]["recipe"].update(id=99, name="Classic lángos")
        for query in ("lang", "langos", "LÁNGOS"):
            matches = await command("search", query=query)
            self.assertIn((99, "Classic lángos"), [(r["id"], r["title"]) for r in matches["items"]])
        original = shopping["shoppingListRecipes"][0]
        extra = [{"recipe": {"id": n, "name": f"Soup {n:02}", "duration": 25}} for n in range(1, 34)]
        shopping["shoppingListRecipes"].extend(extra + [extra[0]])
        try:
            first = await command("search", query="soup")
            second = await command("search", query="soup", page=2)
            self.assertEqual(first["total"], 33)
            self.assertEqual(len(first["items"]), 30)
            self.assertEqual([r["id"] for r in second["items"]], [31,32,33])
            self.assertEqual(first["items"][0]["duration"], 25)
        finally:
            shopping["shoppingListRecipes"] = [original]
        full = await command("search", query="soup", include_catalog=True)
        self.assertFalse(full["incomplete"])
        green, pea = full["items"]
        self.assertEqual((green["favorite"], green["catalog_source"]), (True, "community"))
        self.assertEqual((pea["favorite"], pea["source"]), (False, "official"))
        groups = await command("shopping")
        self.assertEqual(groups["recipes"][0]["name"], "Classic lángos")
        url = str(self.server.make_url("/soup"))
        preview = await command("preview", url=url)
        self.assertIn("Soup", preview["preview"])
        self.assertFalse(self.writes)
        result = await command("save", token=preview["token"])
        self.assertEqual(result["recipe_id"], 123)
        with self.assertRaises(HomeAssistantError):
            await command("save", token=preview["token"])
        self.assertEqual([r[1] for r in self.requests].count("/soup"), 1)
        self.assertEqual(len(self.writes), 1)
        self.page_recipe_title = " Soup  "
        preview = await command("preview", url=url)
        create_recipe = self.runtime["client"].create_recipe

        async def lose_reply_after_write(payload):
            await create_recipe(payload)
            raise TimeoutError

        with patch.object(self.runtime["client"], "create_recipe", side_effect=lose_reply_after_write):
            # A lost reply is reported as an incomplete save; the journal keeps the draft to reconcile.
            with self.assertRaises(HomeAssistantError) as lost:
                await command("save", token=preview["token"])
            self.assertEqual(lost.exception.translation_key, "recipe_save_failed")
        # Recreate the Store object as after an integration restart.
        self.hass.data.pop(DOMAIN + "_draft_journals")
        state = await command("search")
        self.assertEqual(state["pending"]["title"].strip(), "Soup")
        another = await command("preview", url=url)
        with self.assertRaises(HomeAssistantError):
            await command("save", token=another["token"])
        with self.assertRaises(HomeAssistantError):
            await command("recover", token="old")
        self.assertNotIn("token", state["pending"])
        review = await command("search", query="Soup")
        await command("recover", token=review["pending"]["token"])
        self.assertIsNone((await command("search"))["pending"])
        self.assertEqual(len(self.writes), 2)  # Two reviewed saves, zero automatic retries.

    async def test_panel_private_account_access_and_media(self):
        from inspect import unwrap
        from homeassistant.exceptions import Unauthorized
        from custom_components.monsieur_cuisine.recipe_panel import _summary, panel_command

        image = "https://example.invalid/cover"
        for field in ({"landscapeMedia": {"url": image}}, {"landscape": image}, image):
            self.assertEqual(_summary({"thumbnail":field})["image"], image)
        self.assertIsNone(_summary({"thumbnail":{"landscapeMedia":{"url":"javascript:alert(1)"}}})["image"])
        connection = Mock()
        connection.user.is_admin = False
        permissions = connection.user.permissions
        permissions.check_entity.side_effect = lambda entity, policy: policy == "read"
        registry = Mock()
        registry.async_get_entity_id.return_value = "sensor.own"
        with patch("custom_components.monsieur_cuisine.recipe_panel.er.async_get", return_value=registry):
            command = unwrap(panel_command)
            await command(self.hass, connection, {"id":1, "action":"accounts"})
            [account] = connection.send_result.call_args.args[1]
            self.assertEqual(account["id"], self.entry.entry_id)
            self.assertFalse(account["write"])
            with self.assertRaises(Unauthorized):
                await command(self.hass, connection, {"id":2,"action":"save","account":self.entry.entry_id})
            permissions.check_entity.side_effect = lambda *_: False
            await command(self.hass, connection, {"id":3,"action":"accounts"})
            self.assertEqual(connection.send_result.call_args.args[1], [])
            before = len(self.requests)
            with self.assertRaises(Unauthorized):
                await command(self.hass, connection, {"id":4,"action":"search","account":self.entry.entry_id})
            self.assertEqual(len(self.requests), before)

    async def test_shopping_list_ticks_deletes_and_clears_through_the_app_routes(self):
        from homeassistant.components.todo import TodoItem, TodoItemStatus
        from custom_components.monsieur_cuisine.todo import McShoppingList
        account = self.runtime[DATA_ACCOUNT]
        todo = McShoppingList(account, self.entry.entry_id, client=self.runtime["client"])
        todo.hass = self.hass
        peas, lemons = todo.todo_items
        await todo.async_update_todo_item(TodoItem(uid=peas.uid, summary=peas.summary, status=TodoItemStatus.COMPLETED))
        # The entity reloads the list itself right after writing.
        self.assertEqual(self.list_writes[-1], ("PATCH", "recipes/41/ingredients/7", {"isTicked": True}))
        self.assertEqual(todo.todo_items[0].status, TodoItemStatus.COMPLETED)
        with self.assertRaises(HomeAssistantError) as renamed:
            await todo.async_update_todo_item(TodoItem(uid=lemons.uid, summary="limes", status=TodoItemStatus.COMPLETED))
        self.assertEqual(renamed.exception.translation_key, "shopping_rename_unsupported")
        with self.assertRaises(HomeAssistantError) as recipe_line:
            await todo.async_delete_todo_items([todo.todo_items[0].uid])
        self.assertEqual(recipe_line.exception.translation_key, "shopping_delete_recipe_line")
        with self.assertRaises(HomeAssistantError) as unknown:
            await todo.async_update_todo_item(TodoItem(uid="r:404", summary=None, status=TodoItemStatus.COMPLETED))
        self.assertEqual(unknown.exception.translation_key, "shopping_item_unknown")
        await todo.async_delete_todo_items([lemons.uid])
        self.assertEqual(self.list_writes[-1], ("DELETE", "customItems/9", None))
        # Panel actions: a foreign or missing recipe id and a stale or missing list version write nothing.
        from inspect import unwrap
        from custom_components.monsieur_cuisine.recipe_panel import panel_command
        connection = Mock()
        connection.user = Mock(is_admin=True, id="panel-user")
        registry = Mock()
        registry.async_get_entity_id.return_value = "todo.shopping"
        self.enterContext(patch("custom_components.monsieur_cuisine.recipe_panel.er.async_get", return_value=registry))

        async def command(action, **values):
            await unwrap(panel_command)(self.hass, connection, {"id": 1, "account": self.entry.entry_id, "query": "",
                                                                 "page": 1, "action": action, **values})
            return connection.send_result.call_args.args[1]

        writes = len(self.list_writes)
        for values in ({"recipe_item": 999}, {}):
            with self.assertRaises(HomeAssistantError) as refused:
                await command("remove_recipe", **values)
            self.assertEqual(refused.exception.translation_key, "shopping_list_changed")
        for values in ({"version": "stale"}, {}):
            with self.assertRaises(HomeAssistantError):
                await command("clear", **values)
        self.assertEqual(len(self.list_writes), writes)
        await command("remove_recipe", recipe_item=41)
        version = (await command("shopping"))["version"]
        await command("clear", version=version)
        self.assertEqual(self.list_writes[-2:], [("DELETE", "recipes/41", None), ("DELETE", "all", None)])

    async def test_copy_shopping_list_to_a_household_todo_without_duplicates(self):
        from homeassistant.core import SupportsResponse
        items, calls = [], []

        async def get_items(call):
            snapshot = [dict(item) for item in items]
            await asyncio.sleep(0.01)  # let a parallel copy read the same state if nothing serializes them
            return {"todo.household": {"items": snapshot}}

        async def add_item(call):
            calls.append(("add", call.data["item"]))
            items.append({"uid": f"u{len(items)}", "summary": call.data["item"],
                          "description": call.data["description"], "status": "needs_action"})

        async def update_item(call):
            calls.append(("update", call.data["item"], call.data["rename"]))

        self.hass.services.async_register("todo", "get_items", get_items, supports_response=SupportsResponse.ONLY)
        self.hass.services.async_register("todo", "add_item", add_item)
        self.hass.services.async_register("todo", "update_item", update_item)
        self.hass.states.async_set("todo.household", "0", {"supported_features": 127})
        service = self.hass.services.async_call
        data = {"target": "todo.household"}
        preview = await service(DOMAIN, "copy_shopping_list", {**data, "dry_run": True}, blocking=True, return_response=True)
        self.assertEqual((preview["added"], calls), (1, []))
        # Two copies at the same time (panel and an automation) add the item once.
        first, twin = await asyncio.gather(*(service(DOMAIN, "copy_shopping_list", data, blocking=True, return_response=True)
                                             for _ in range(2)))
        self.assertEqual(sorted([first["added"], twin["added"]]), [0, 1])
        if not first["added"]:
            first = twin
        self.assertEqual(calls, [("add", "½ cup peas")])
        self.assertIn(f"monsieur-cuisine:{self.entry.entry_id}:peas", items[0]["description"])
        again = await service(DOMAIN, "copy_shopping_list", data, blocking=True, return_response=True)
        self.assertEqual((again["added"], again["updated"], again["unchanged"]), (0, 0, 1))
        account = self.runtime[DATA_ACCOUNT]
        for recipe in self.shopping["shoppingListRecipes"]:
            for row in recipe["recipe"]["ingredients"]:
                if row.get("name") == "peas":
                    row["amount"] = "1"
        await account.async_refresh()
        changed = await service(DOMAIN, "copy_shopping_list", data, blocking=True, return_response=True)
        self.assertEqual((changed["added"], changed["updated"]), (0, 1))
        self.assertEqual(calls[-1], ("update", "u0", "1 cup peas"))
        self.hass.states.async_set("todo.plain", "0", {"supported_features": 1})
        with self.assertRaises(HomeAssistantError) as refused:
            await service(DOMAIN, "copy_shopping_list", {"target": "todo.plain"}, blocking=True, return_response=True)
        self.assertEqual(refused.exception.translation_key, "copy_target_unsupported")
        # The integration's own list (tick and delete only) is never a copy target.
        self.hass.states.async_set("todo.own", "0", {"supported_features": 6})
        with self.assertRaises(HomeAssistantError) as own:
            await service(DOMAIN, "copy_shopping_list", {"target": "todo.own"}, blocking=True, return_response=True)
        self.assertEqual(own.exception.translation_key, "copy_target_unsupported")

    async def test_recipe_links_reach_only_public_addresses(self):
        from custom_components.monsieur_cuisine.recipe_fetch import check_public
        for host in ("127.0.0.1", "192.168.1.10", "10.0.0.1", "169.254.169.254", "100.64.0.1", "::1", "::ffff:127.0.0.1",
                     "64:ff9b::7f00:1", "fec0::1", "2002:c0a8:10a::1", "2001:0:4136:e378:8000:63bf:3fff:fdd2",
                     "224.0.0.1", "0.0.0.0", "not-an-address"):
            self.assertFalse(self.address_allowed(host), host)
        self.assertTrue(self.address_allowed("8.8.8.8"))
        for url in ("http://192.168.1.10/recipe", "ftp://example.com/x", "http://exa mple.com/x"):
            with self.assertRaises(HomeAssistantError, msg=url):
                await check_public(self.hass, url)
        await check_public(self.hass, "https://8.8.8.8/recipe")
        # The connection's own name resolution keeps public addresses only (no rebinding to a local one).
        from custom_components.monsieur_cuisine.recipe_fetch import PublicResolver
        resolver = PublicResolver()
        resolver._inner = Mock(resolve=AsyncMock(return_value=[{"host": "10.0.0.1"}, {"host": "8.8.8.8"}]))
        self.assertEqual(await resolver.resolve("recipes.example"), [{"host": "8.8.8.8"}])
        resolver._inner.resolve.return_value = [{"host": "192.168.1.2"}]
        with self.assertRaises(OSError):
            await resolver.resolve("recipes.example")
        # A redirect is checked again before it is followed.
        with self.assertRaises(HomeAssistantError) as hop:
            await self.hass.services.async_call(DOMAIN, SERVICE_SEND_RECIPE, {
                "url": str(self.server.make_url("/hop")), "dry_run": True}, blocking=True, return_response=True)
        self.assertEqual(hop.exception.translation_key, "recipe_page_not_public")

    async def test_service_preview_write_and_explicit_account(self):
        service = self.hass.services.async_call
        data = {"recipe": {"@type": "Recipe", "name": "Soup", "recipeInstructions": ["30 sec/speed 5"]},
                "dry_run": True}
        result = await service(DOMAIN, SERVICE_SEND_RECIPE, data, blocking=True, return_response=True)
        self.assertEqual(result["steps"][0]["setting"], "30 sec / speed 5")
        url_data = {"url": str(self.server.make_url("/soup")), "dry_run": True}
        imported = await service(DOMAIN, SERVICE_SEND_RECIPE, url_data, blocking=True, return_response=True)
        self.assertEqual(imported["steps"][0], {"title": "Mix", "setting": "30 sec / speed 5"})
        self.assertFalse(self.writes)
        other = Mock(entry_id="second-account")
        self.hass.config_entries.async_entries.return_value.append(other)
        self.hass.data[DOMAIN][other.entry_id] = {**self.runtime, "client": Mock()}
        with self.assertRaises(HomeAssistantError):
            await service(DOMAIN, SERVICE_SEND_RECIPE, data, blocking=True, return_response=True)
        self.runtime["coordinator"].async_request_refresh = AsyncMock()
        data.update(dry_run=False, config_entry_id=self.entry.entry_id)
        result = await service(DOMAIN, SERVICE_SEND_RECIPE, data, blocking=True, return_response=True)
        self.assertEqual(result["recipe_id"], 123)
        self.assertEqual(len(self.writes), 1)
        self.assertEqual(self.writes[0]["languageLocale"], "en-US")
        self.assertEqual(self.writes[0]["status"], "draft")
        self.runtime["coordinator"].async_request_refresh.assert_awaited_once()

        # Update exactly the newly returned account draft, before private completion.
        data["recipe_id"] = result["recipe_id"]
        updated = await service(DOMAIN, SERVICE_SEND_RECIPE, data, blocking=True, return_response=True)
        self.assertEqual(updated["recipe_id"], result["recipe_id"])
        writes = [(method, path) for method, path, _ in self.requests if method in ("POST", "PUT")]
        self.assertEqual(writes, [("POST", "/api/v3/auth/user/recipes/"),
                                  ("PUT", "/api/v3/auth/user/recipes/123")])
        self.assertEqual(self.writes[0]["servingSizes"][0]["steps"], self.writes[1]["servingSizes"][0]["steps"])


if __name__ == "__main__":
    main()
