"""Read-only calendar and shopping entities with an isolated HA platform stub."""
import asyncio
from datetime import UTC, date, datetime, time, timedelta
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
from unittest.mock import AsyncMock
from zoneinfo import ZoneInfo

COMPONENT = Path(__file__).resolve().parents[1] / "custom_components" / "monsieur_cuisine"


def _platform(monkeypatch, name, zone):
    class Entity:
        def __class_getitem__(cls, item):
            return cls

        def __init__(self, coordinator):
            self.coordinator = coordinator

        available = True

    def stub(path, **fields):
        module = ModuleType(path)
        vars(module).update(fields)
        monkeypatch.setitem(sys.modules, path, module)

    stub("_plan_test", __path__=[str(COMPONENT)])
    stub("_plan_test.coordinator", McAccountCoordinator=object)
    stub("_plan_test.entity", main_device_id=str)
    stub("_plan_test.mcbridge.client", McClient=object, McApiError=ValueError)
    stub("homeassistant", __path__=[])
    stub("_plan_test.const", DATA_ACCOUNT="account", DOMAIN="test")
    stub("homeassistant.components.calendar", CalendarEntity=object, CalendarEvent=SimpleNamespace)
    stub("homeassistant.components.todo", TodoListEntity=object, TodoItem=SimpleNamespace,
         TodoItemStatus=SimpleNamespace(COMPLETED="completed", NEEDS_ACTION="needs_action"),
         TodoListEntityFeature=SimpleNamespace(UPDATE_TODO_ITEM=4, DELETE_TODO_ITEM=2))
    stub("homeassistant.core", HomeAssistant=object)
    stub("homeassistant.config_entries", ConfigEntry=object)
    stub("homeassistant.exceptions", HomeAssistantError=Exception)
    stub("homeassistant.helpers.device_registry", DeviceInfo=dict)
    stub("homeassistant.helpers.entity_platform", AddEntitiesCallback=object)
    stub("homeassistant.helpers.update_coordinator", CoordinatorEntity=Entity)
    stub("homeassistant.util", dt=SimpleNamespace(DEFAULT_TIME_ZONE=zone,
         as_local=lambda t: t.astimezone(zone), as_utc=lambda t: t.astimezone(UTC)))
    spec = spec_from_file_location("_plan_test." + name, COMPONENT / (name + ".py"))
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_ha_local_day_dst_and_chunk_boundary(monkeypatch):
    for region in ("Asia/Nicosia", "Europe/Berlin"):
        zone = ZoneInfo(region)
        platform = _platform(monkeypatch, "calendar", zone)
        for transition, first_span in [(date(2026, 3, 29), 30), (date(2026, 10, 25), 29)]:
            first = transition - timedelta(days=3)
            stop = first + timedelta(days=36)
            midnight = lambda day: datetime.combine(day, time.min, zone)
            days = [first + timedelta(days=n) for n in range(-1, 37)]
            rows = [{"id": d.toordinal(), "plannedTime": d.isoformat(), "recipe": {"name": str(d)}} for d in days]

            async def fetch(start, end):
                return {"weeklyPlanner": [r for r, d in zip(rows, days)
                                          if start <= midnight(d).timestamp() <= end]}

            client = SimpleNamespace(language="en-US", get_weekly_planner=AsyncMock(side_effect=fetch))
            cal = platform.McWeeklyPlanner(SimpleNamespace(data={}), client, "entry")
            events = asyncio.run(cal.async_get_events(None, (midnight(first) + timedelta(hours=2)).astimezone(UTC),
                                                      midnight(stop).astimezone(UTC)))
            assert [(e.start, e.end) for e in events] == [(d, d + timedelta(days=1)) for d in days[1:-1]]
            cut = midnight(first + timedelta(days=first_span)).timestamp()
            calls = [c.args for c in client.get_weekly_planner.await_args_list]
            assert calls == [(midnight(first).timestamp(), cut), (cut, midnight(stop).timestamp())]
            assert all(end - start <= 30 * 86400 for start, end in calls)
            client.get_weekly_planner.reset_mock()
            assert asyncio.run(cal.async_get_events(None, midnight(stop), midnight(stop))) == []
            client.get_weekly_planner.assert_not_awaited()
            if transition.month == 10:
                # These local times have identical wall clocks but different instants.
                repeated = datetime(2026, 10, 25, 1, 30, tzinfo=UTC).astimezone(zone)
                fold_events = asyncio.run(cal.async_get_events(None, repeated.replace(fold=0), repeated))
                assert [event.start for event in fold_events] == [transition]


def test_open_and_ticked_rows_match_source_after_refresh(monkeypatch):
    todo = _platform(monkeypatch, "todo", ZoneInfo("Europe/Berlin"))
    peas = {"id": 12, "name": "peas", "amount": "½", "unit": "cup", "isTicked": "false"}
    extra = dict(peas, id=13, amount="2", isTicked=True)
    free = {"id": 12, "name": "lemons", "amount": 3, "isTicked": False}
    coordinator = SimpleNamespace(data={})
    entity = todo.McShoppingList(coordinator, "entry")

    def refresh(rows, custom):
        coordinator.data = {"shopping": {"shoppingListRecipes": [{"recipe": {"ingredients": rows}}],
                                         "shoppingListCustomItems": custom}}
        return [(e.uid, e.summary, e.status) for e in entity.todo_items]

    assert refresh([peas, extra], [free]) == [
        ("r:12", "½ cup peas", "needs_action"), ("r:13", "2 cup peas", "completed"),
        ("c:12", "3 lemons", "needs_action")]
    assert refresh([dict(extra, isTicked=False), dict(peas, isTicked=True)], [dict(free, isTicked="1")]) == [
        ("r:13", "2 cup peas", "needs_action"), ("r:12", "½ cup peas", "completed"),
        ("c:12", "3 lemons", "completed")]
    rows = refresh([peas, peas], [dict(free, id=None)])
    assert [uid for uid, _, _ in rows] == [None, None, None]
