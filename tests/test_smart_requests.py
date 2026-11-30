"""Exercise physically issued pairing challenges and the local reply window."""
import asyncio
import base64
import json
import sys
import time
from pathlib import Path

import pytest
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

sys.path.append(str(Path(__file__).resolve().parents[1] / "custom_components" / "monsieur_cuisine"))
from mcbridge import recipe_requests
from mcbridge.client import rejection_note
from mcbridge.grpcstatus import DeviceStatus
from mcbridge.smart import open_recipe_request, pairing_request, read_pairing_qr


def fixture_qr():
    return {"deviceID": "fixture-smart", "cipherText": "opaque fixture",
            "aesKey": base64.b64encode(bytes(16)).decode(),
            "iv": base64.b64encode(bytes(range(16))).decode()}


@pytest.mark.parametrize("changed", [{"iv": " "}, {"aesKey": "!!"}, {"iv": "AAAA"},
                                    {"deviceID": None}, {"cipherText": ""}])
def test_invalid_display_challenge(changed):
    with pytest.raises(ValueError, match="Invalid Smart pairing QR"):
        read_pairing_qr(json.dumps({**fixture_qr(), **changed}))


def test_pairing_binds_only_the_two_identities_to_the_displayed_challenge():
    code = read_pairing_qr(json.dumps(fixture_qr()))
    request = pairing_request(code, "home-assistant-fixture")
    cipher = Cipher(algorithms.AES(bytes(16)), modes.CBC(bytes(range(16))))
    for field, expected in (("AesCompanionAppId", "home-assistant-fixture"), ("AesDeviceId", "fixture-smart")):
        decoder = cipher.decryptor()
        data = decoder.update(base64.b64decode(request[field])) + decoder.finalize()
        assert data[:-data[-1]].decode() == expected
        assert data[-data[-1]:] == bytes([data[-1]]) * data[-1]
    assert request["PairingRecord"] == code["cipherText"]
    assert set(request).isdisjoint({"aesKey", "iv"})


def test_only_the_current_request_can_be_completed(monkeypatch):
    async def run():
        monkeypatch.setattr(recipe_requests, "REPLY_WINDOW_SECONDS", 0.03)
        seen = []
        tracker = recipe_requests.RecipeRequests("our-app", lambda: seen.append(tracker.by_device["smart"].status))
        first = tracker.begin("smart", 17, "Sample")
        stamp = int(time.time() * 1000)

        def frame(info, device="smart", app="our-app", when=stamp):
            tracker.receive(DeviceStatus(device_id=device, app_connecting_id=app, event_timestamp=when,
                                         extra_info=json.dumps(info)))

        ack = {"command": 2, "isAllowed": True, "recipeID": 17}
        frame(ack, app="iphone")
        frame(ack, device="another-smart")
        frame(ack, when=0)
        frame(ack, when=stamp - 60000)
        frame({**ack, "recipeID": 99})
        frame({**ack, "command": 3})
        frame({**ack, "isAllowed": "true"})
        frame({"command": 2})
        assert seen == ["awaiting_confirmation"]
        frame({**ack, "isAllowed": False})
        assert first.status == "declined"
        second = tracker.begin("smart", 18, "Second")
        tracker.update("smart", "request_failed", first)
        assert second.status == "awaiting_confirmation"
        await asyncio.sleep(0.06)
        assert second.status == "no_reply"
        frame({**ack, "recipeID": 18})
        assert second.status == "no_reply"
        tracker.close()

    asyncio.run(run())


@pytest.mark.parametrize(("allowed", "expected"), [(True, "accepted"), (False, "declined")])
def test_reply_from_the_end_of_the_smart_dialog_is_recorded(monkeypatch, allowed, expected):
    async def run():
        loop = asyncio.get_running_loop()
        monotonic_start = loop.time()
        wall_start = time.time()
        elapsed = 0
        monkeypatch.setattr(loop, "time", lambda: monotonic_start + elapsed)
        monkeypatch.setattr(time, "time", lambda: wall_start + elapsed)

        tracker = recipe_requests.RecipeRequests("ha", lambda: None)
        request = tracker.begin("smart", 17, "Sample")
        # The user answers at 4:59. The reply reaches HA six seconds later.
        elapsed = 305
        after_due_timers = loop.create_future()
        loop.call_later(0, after_due_timers.set_result, None)
        await after_due_timers
        assert request.status == "awaiting_confirmation"
        tracker.receive(DeviceStatus(
            device_id="smart", app_connecting_id="ha",
            event_timestamp=int((wall_start + 299) * 1000),
            extra_info=json.dumps({"command": 2, "isAllowed": allowed, "recipeID": 17}),
        ))
        assert request.status == expected
        tracker.close()

    asyncio.run(run())


@pytest.mark.parametrize(("title", "language"), [("Hazelnut truffles", "en-US"), ('Trüffel "mit Nüssen"', "de-DE")])
def test_display_request_uses_the_companions_two_string_layers(title, language):
    body = json.loads(json.dumps(open_recipe_request("test-smart", "test-app", 17, title, language)))
    execution = json.loads(body["ExecuteInfo"])
    assert set(execution) == {"command", "data"}
    assert execution["command"] == 2
    assert json.loads(execution["data"]) == {"RecipeId": 17, "RecipeName": title, "language": language}


def test_confirmed_connection_is_fresh_and_belongs_to_this_companion_and_smart():
    async def run():
        tracker = recipe_requests.RecipeRequests("ha", lambda: None)
        contacted = asyncio.Event()
        calls = []

        async def connect():
            calls.append("connect")
            contacted.set()

        async def check(allow):
            return await tracker.ensure_connected("smart", allow_switch=allow,
                                                  fresh_since=time.time() - 60, connect=connect)

        def frame(device, app, state, offset=0):
            tracker.receive(DeviceStatus(device_id=device, app_connecting_id=app,
                                         iot_connection_status=state, event_timestamp=int((time.time()+offset)*1000)))

        pending = asyncio.create_task(check(True))
        await contacted.wait()
        assert await check(True) == "await_existing"
        frame("other-smart", "ha", "CONNECT")
        frame("smart", "ha", "CONNECT", -70)
        frame("smart", "ha", "CONNECT", 120)
        frame("smart", "iphone", "CONNECT")
        assert tracker.connection_attributes("smart")["last_reported_controller"] == "other"
        assert "iphone" not in str(tracker.connection_attributes("smart"))
        await asyncio.sleep(0)
        assert not pending.done()
        frame("smart", "ha", "CONNECT")
        assert await pending == "connected"
        assert tracker.connection_attributes("smart")["last_reported_controller"] == "home_assistant"
        assert await check(False) == "connected"
        frame("smart", "ha", "DISCONNECT", -5)
        assert await check(False) == "connected"
        frame("smart", "ha", "DISCONNECT")
        assert await check(False) == "connection_required"
        assert calls == ["connect"]

        contacted.clear()
        pending = asyncio.create_task(check(True))
        await contacted.wait()
        tracker.close()
        assert await pending == "connection_unconfirmed"

    asyncio.run(run())


@pytest.mark.parametrize("body, expected", [
    ({"code": 80012, "message": "Invalid  request\nfor device"}, "Invalid request for device"),
    ({"code": 80012, "message": "CONNECT is not possible now"}, "CONNECT is not possible now"),
    ({"code": 80012, "message": "token fixture-device-token is invalid"}, "Smart request rejected"),
    ({"code": 80012, "message": "unknown device fixture-smart"}, "Smart request rejected"),
    ({"code": 80012, "message": {"nested": "fixture-device-token"}}, "Smart request rejected"),
    ({"code": 80012, "message": "  "}, "Smart request rejected"),
    ({"code": 80012}, "Smart request rejected"),
    (None, "Smart request rejected"),
    ({"code": 80012, "message": "x" * 500}, "x" * 120),
])
def test_refusal_reason_is_short_and_never_repeats_a_credential(body, expected):
    assert rejection_note(body, "fixture-device-token", "fixture-smart", None) == expected


def test_refused_favourites_are_not_requested_again_for_ten_minutes(monkeypatch):
    from mcbridge import client as module
    reader = module.McClient(None, None, language="en-US")
    calls = []

    async def refuse(method, path, **options):
        calls.append(path)
        raise module.McApiError(400, 90002, "Invalid request header")

    monkeypatch.setattr(reader, "_request", refuse)
    for _ in range(2):
        with pytest.raises(module.McApiError):
            asyncio.run(reader.favorite_recipes())
    assert calls == ["api/v2/bookmarks/recipe/details/page/1/size/12", "api/v2/bookmarks/details/page/1/size/12"]
    monkeypatch.setattr(module.time, "monotonic", lambda: reader._favorites_failed[0] + 601)
    with pytest.raises(module.McApiError):
        asyncio.run(reader.favorite_recipes())
    assert len(calls) == 4


def test_companion_route_sends_the_app_headers(monkeypatch):
    from mcbridge import client as module
    reader = module.McClient(None, None, language="en-US")
    seen = []

    async def answer(method, path, **options):
        seen.append((path, options.get("extra_headers")))
        if "recipe/details" in path:
            raise module.McApiError(500, None, "")
        return {"bookmarks": [{"recipe": {"id": 7}}], "totalPage": 1}

    monkeypatch.setattr(reader, "_request", answer)
    assert asyncio.run(reader.favorite_recipes()) == [{"id": 7}]
    assert seen == [("api/v2/bookmarks/recipe/details/page/1/size/12", None),
                    ("api/v2/bookmarks/details/page/1/size/12",
                     {"Device-Type": "android", "AppMinorVersion": "10040315"})]
