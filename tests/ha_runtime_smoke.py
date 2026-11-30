"""Run separately from the stubbed unit suite, with Home Assistant Core installed."""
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
from custom_components.monsieur_cuisine.const import DATA_ACCOUNT, DATA_LIVE, DOMAIN, SERVICE_SEND_RECIPE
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
        self.shopping = {
            "shoppingListRecipes": [{"recipe": {"ingredients": [
                {"id": 7, "amount": "½", "unit": "cup", "name": "peas", "isTicked": False}]}}],
            "shoppingListCustomItems": [{"id": 9, "name": "lemons", "amount": 2, "isTicked": True}],
        }
        self.planner = {"weeklyPlanner": [
            {"id": 1, "plannedTime": "2026-10-24 00:00:00", "recipe": {"name": "Pasta"}},
            {"id": 2, "plannedTime": "2026-10-25 00:00:00", "recipe": {"name": "Pea soup", "duration": 30}},
        ]}
        self.writes = []

        async def handle(request):
            self.requests.append((request.method, request.path, request.headers.get("Accept-Language")))
            if request.path == "/soup":
                recipe = {"@type": "Recipe", "name": "Soup", "recipeInstructions": "Mix for 30 seconds on speed 5."}
                return web.Response(text='<script type="application/ld+json">' + json.dumps(recipe) + '</script>',
                                    content_type="text/html")
            if request.path.endswith("/devices"):
                data = {"devices": []}
            elif request.path.endswith("/shoppingList"):
                data = self.shopping
            elif "/weeklyPlanner/detail/" in request.path:
                data = self.planner
            elif request.path.rstrip("/").endswith("/recipes"):
                if request.method == "POST":
                    self.writes.append(await request.json())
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

    async def test_english_mode_display_preserves_legacy_state_keys(self):
        live = self.runtime[DATA_LIVE]
        live.data = DeviceLiveStatus(device_mode="dämpfen")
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


if __name__ == "__main__":
    main()
