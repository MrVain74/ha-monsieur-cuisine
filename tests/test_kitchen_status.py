"""Exercise the production status decoder, live timer and blueprint templates."""
import asyncio
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace

from jinja2 import Environment, StrictUndefined
import yaml

from test_connection_evidence import NS, _coord, push


class BlueprintLoader(yaml.SafeLoader):
    pass


BlueprintLoader.add_constructor("!input", lambda loader, node: loader.construct_scalar(node))
path = Path(__file__).resolve().parents[1] / "blueprints/automation/monsieur_cuisine/koch_benachrichtigung.yaml"
blueprint = yaml.load(path.read_text(), Loader=BlueprintLoader)
jinja = Environment(undefined=StrictUndefined)
jinja.filters["bool"] = bool


def notification(before, after, language, *, automatic_step_end=False, automatic_only=True):
    for trigger in blueprint["triggers"]:
        targets = trigger.get("to")
        if before == after or after not in (targets if isinstance(targets, list) else [targets]):
            continue
        language_template = jinja.from_string(blueprint["variables"]["v_en"])
        english = language_template.render(v_language="auto", v_kochzustand="sensor.state",
                                           state_attr=lambda entity, key: language).strip() == "True"
        context = dict(trigger=SimpleNamespace(id=trigger["id"], from_state=SimpleNamespace(
            state=before, attributes={"automatic_step_end": automatic_step_end})),
            v_bei_schritt=True, v_bei_fertig=True, v_nur_selbsttaetig=automatic_only,
            v_en=english, v_rezeptname="", v_schritt_text="", v_schritt_inhalt="")
        def render(template):
            return jinja.from_string(template).render(context).strip()
        if render(blueprint["conditions"][0]["value_template"]) != "True":
            return None
        for action in blueprint["actions"][0]["choose"]:
            if render(action["conditions"]) == "True":
                return render(action["sequence"][0]["data"]["message"])
    return None


def test_countdown_and_elapsed_are_distinct():
    decode = NS["decode_status"]
    countdown = decode(extra_info='{"isUpwardTimer":false,"remainingTime":0,"totalTime":20000}')
    assert (countdown.is_countdown, countdown.remaining_seconds) == (True, 0)
    elapsed = decode(extra_info='{"isUpwardTimer":true,"runningTime":12000}')
    assert (elapsed.is_countdown, elapsed.elapsed_seconds, elapsed.remaining_seconds) == (False, 12, None)
    assert countdown.kitchen_state is None


def test_intermediate_step_and_final_recipe_each_notify_once_in_selected_language():
    async def run(language):
        live = _coord()
        messages = []
        last = None
        for command in ("running", "step_done", "step_done", "prepare", "running", "recipe_done", "done"):
            push(live, commandType=command, speed=10, remainingTime=20000)
            state = live.data["smart"]
            message = notification(last, state.command_type, language)
            if message:
                messages.append(message)
            if command == "step_done":
                assert state.kitchen_state == "step_done"
                push(live, speed=10)
                assert live.data["smart"].kitchen_state == "step_done"
            last = command
        await live.async_stop()
        return messages
    assert asyncio.run(run("en")) == ["Step finished.", "Cooking finished."]
    assert asyncio.run(run("de")) == ["Ein Schritt ist fertig.", "Der Kochvorgang ist abgeschlossen."]


def test_pause_stop_stale_and_reconnect_do_not_emit_completion():
    for previous in ("pause", "stop", "recipe_stop", "unknown", "unavailable", "done"):
        for automatic_only in (True, False):
            assert notification(previous, "recipe_done", "en", automatic_only=automatic_only) is None
    assert notification("step_done", "recipe_done", "en") is None
    assert notification("step_done", "recipe_done", "en", automatic_step_end=True) == "Cooking finished."


def test_expiry_without_another_device_push(monkeypatch):
    async def run():
        live = _coord()
        monkeypatch.setitem(NS, "LIVE_STALE_AFTER", timedelta(milliseconds=10))
        push(live, commandType="running")
        when = live.last_usable["smart"]
        await asyncio.sleep(.04)
        assert live.data == {} and live.gesetzt[-1] == {}
        assert live.last_usable["smart"] == when
        assert live.connection_state("smart", "DISCONNECT", when - timedelta(minutes=1)) is None
        await live.async_stop()
    asyncio.run(run())


def test_active_scale_with_raw_mode_zero_is_shown_as_weighing():
    frame = bytearray(38)
    frame[:4] = bytes.fromhex("aa002502")
    status = NS["decode_status"](frame.hex(), '{"commandType":"start","cookMode":17}')
    assert status.device_mode == "aus" and status.kitchen_state == "weighing"


def test_stream_reconnect_discards_replayed_running_and_done(monkeypatch):
    async def run():
        live = _coord()
        stamp = int(NS["utcnow"]().timestamp())
        second_stream = asyncio.Event()
        connections = 0

        async def stream(*args):
            nonlocal connections
            connections += 1
            for command in ("running", "done"):
                yield NS["DeviceStatus"](device_id="smart", event_timestamp=stamp,
                                         extra_info='{"commandType":"' + command + '"}')
            if connections == 2:
                second_stream.set()
                await asyncio.Event().wait()

        monkeypatch.setitem(NS, "stream_device_status", stream)
        monkeypatch.setitem(NS, "LIVE_RETRY_START", 0)
        live._task = asyncio.create_task(live._laufen())
        try:
            await asyncio.wait_for(second_stream.wait(), 1)
            assert connections == 2
            assert "smart" not in live.data
            assert len(live.gesetzt) == 3  # running, done, then stream loss
        finally:
            await live.async_stop()
    asyncio.run(run())
