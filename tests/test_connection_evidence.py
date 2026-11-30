"""Feed device-scoped evidence into the actual live coordinator."""
import asyncio
from datetime import timedelta
import json

from test_live_reconnect import NS, _coord


def push(live, device="smart", *, connection="", stamp=0, **fields):
    live._verarbeiten(NS["DeviceStatus"](device_id=device, device_model="MC3.0",
                                         iot_connection_status=connection, event_timestamp=stamp,
                                         extra_info=json.dumps(fields)))


def test_fresh_turbo_start_stop_with_old_disconnected_poll():
    async def run():
        live = _coord()
        old = NS["utcnow"]() - timedelta(minutes=4)
        for command in ("start", "stop"):
            push(live, commandType=command, cookMode=1)
            assert live.data["smart"].command_type == command
            assert live.connection_state("smart", "DISCONNECT", old) is True
        assert live.connection_state("other", "DISCONNECT", old) is False
        await live.async_stop()
    asyncio.run(run())


def test_newer_explicit_disconnect_is_visible():
    async def run():
        live = _coord()
        push(live, commandType="running")
        later = live.last_usable["smart"] + timedelta(seconds=1)
        assert live.connection_state("smart", "DISCONNECT", later) is False
        live.invalidate_before("smart", later)
        assert "smart" not in live.data
        push(live, connection="DISCONNECT")
        assert live.connection_state("smart", None, None) is False
        assert "smart" not in live.data
        await live.async_stop()
    asyncio.run(run())


def test_missing_poll_status_is_unknown():
    live = _coord()
    for status in (None, "", "UNKNOWN"):
        assert live.connection_state("smart", status, NS["utcnow"]()) is None


def test_empty_message_preserves_last_usable_timestamp(monkeypatch):
    async def run():
        live = _coord()
        push(live, commandType="stop")
        first = live.last_usable["smart"]
        timer = live._expiry["smart"]
        monkeypatch.setitem(NS, "utcnow", lambda: first + timedelta(minutes=1))
        for fields in ({}, {"unrelated": 1}, {"command": 2, "recipeID": 7}):
            push(live, **fields)
        push(live, device="", commandType="running")
        assert live.last_usable == {"smart": first}
        assert live._expiry["smart"] is timer
        assert live.data["smart"].command_type == "stop"
        await live.async_stop()
    asyncio.run(run())


def test_partial_frames_preserve_recipe_until_disconnect():
    async def run():
        live = _coord()
        cached = {"title": "Soup", "servingSizes": []}
        live._recipe_ids["smart"] = 42
        live.recipes["smart"] = cached
        push(live, commandType="running", stepIndex=1)
        assert live.recipes["smart"] is cached
        assert live._recipe_ids["smart"] == 42
        push(live, connection="DISCONNECT")
        assert "smart" not in live.recipes
        await live.async_stop()
    asyncio.run(run())


def test_manual_frame_discards_previous_recipe_and_step_completion():
    async def run():
        live = _coord()
        live._recipe_ids["smart"] = 42
        live.recipes["smart"] = {"title": "Soup"}
        push(live, commandType="step_done", stepIndex=1, recipeID=42)
        push(live, stepIndex=1)
        assert live.data["smart"].command_type == "step_done"
        push(live, stepIndex=1, recipeID=0)
        assert live.data["smart"].command_type is None
        assert "smart" not in live.recipes
        assert "smart" not in live._recipe_ids
        await live.async_stop()
    asyncio.run(run())


def test_push_received_while_device_poll_is_in_flight(monkeypatch):
    from types import SimpleNamespace
    from unittest.mock import AsyncMock

    async def run():
        live = _coord()
        at = NS["utcnow"]()
        clock = [at]
        monkeypatch.setitem(NS, "utcnow", lambda: clock[0])

        async def devices():
            clock[0] += timedelta(seconds=2)
            push(live, commandType="running")
            clock[0] += timedelta(seconds=1)
            return [{"id": "smart", "iotConnectionStatus": "DISCONNECT"}]

        hub = SimpleNamespace(data={NS["DOMAIN"]: {"entry": {"live": live}}})
        client = SimpleNamespace(get_devices=devices, list_own_recipes=AsyncMock(return_value={"total": 1}))
        coordinator = NS["McCoordinator"](hub, SimpleNamespace(entry_id="entry"), client)
        result = await coordinator._async_update_data()
        assert result["polled_at"] == at
        assert live.connection_state("smart", "DISCONNECT", result["polled_at"]) is True
        assert live.data["smart"].command_type == "running"
        await live.async_stop()

    asyncio.run(run())
