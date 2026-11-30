"""Track the local confirmation window for a single outstanding request per Smart."""
from __future__ import annotations

import asyncio
import json
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime

from .grpcstatus import DeviceStatus

# The Smart's recipe dialog showed 4:52 remaining. Allow five minutes at the
# display and another 30 seconds for its reply to reach Home Assistant.
REPLY_WINDOW_SECONDS = 5 * 60 + 30
CONNECT_WINDOW_SECONDS = 60
PENDING_STATES = {"awaiting_confirmation", "delivery_unknown"}


def _event_seconds(raw: int) -> float:
    if raw > 10**18:
        return raw / 10**9
    if raw > 10**15:
        return raw / 10**6
    if raw > 10**12:
        return raw / 1000
    return raw


def _at_or_after(stamp: float, cutoff: float) -> bool:
    # Compare in the precision common to the received frame and the local clock.
    return stamp >= (int(cutoff) if stamp % 1 == 0 else int(cutoff * 1000) / 1000)


@dataclass
class RecipeRequest:
    recipe_id: int
    title: str
    started: float
    status: str = "awaiting_confirmation"


class RecipeRequests:
    def __init__(self, companion_id: str, notify: Callable[[], None]) -> None:
        self._companion_id = companion_id
        self._notify = notify
        self.by_device: dict[str, RecipeRequest] = {}
        self._timers: dict[str, asyncio.TimerHandle] = {}
        self._connections: dict[str, tuple[float, str]] = {}
        self._connecting: dict[str, tuple[float, asyncio.Event]] = {}

    def _is_connected(self, device: str, since: float) -> bool:
        stamp, controller = self._connections.get(device, (0, "unknown"))
        return controller == "home_assistant" and _at_or_after(stamp, since)

    def connection_attributes(self, device: str) -> dict[str, str]:
        report = self._connections.get(device)
        if report is None:
            return {}
        stamp, controller = report
        return {"last_reported_controller": controller,
                "controller_reported_at": datetime.fromtimestamp(stamp, UTC).isoformat()}

    async def ensure_connected(self, device: str, *, allow_switch: bool, fresh_since: float,
                               connect: Callable[[], Awaitable[None]]) -> str:
        """Switch only on request and wait for the Smart to identify this companion."""
        if device in self._connecting or device in self._timers:
            return "await_existing"
        if self._is_connected(device, fresh_since):
            return "connected"
        if not allow_switch:
            return "connection_required"
        confirmation = asyncio.Event()
        started = time.time()
        self._connecting[device] = (started, confirmation)
        try:
            await connect()
            try:
                await asyncio.wait_for(confirmation.wait(), CONNECT_WINDOW_SECONDS)
            except TimeoutError:
                return "connection_unconfirmed"
            return "connected" if self._is_connected(device, started) else "connection_unconfirmed"
        finally:
            self._connecting.pop(device, None)

    def _observe_connection(self, frame: DeviceStatus, stamp: float) -> None:
        device = frame.device_id
        state = frame.iot_connection_status.upper()
        if not device or state not in ("CONNECT", "DISCONNECT") or not 0 < stamp <= time.time() + 1:
            return
        previous, _ = self._connections.get(device, (0, "unknown"))
        if stamp < previous:
            return
        controller = "disconnected"
        if state == "CONNECT":
            controller = "other" if frame.app_connecting_id else "unknown"
            if frame.app_connecting_id and frame.app_connecting_id == self._companion_id:
                controller = "home_assistant"
        self._connections[device] = (stamp, controller)
        if controller == "home_assistant" and (pending := self._connecting.get(device)) and _at_or_after(stamp, pending[0]):
            pending[1].set()

    def clear_connections(self) -> None:
        self._connections.clear()

    def begin(self, device: str, recipe_id: int, title: str) -> RecipeRequest:
        if device in self._timers:
            raise ValueError("A recipe request is already awaiting confirmation")
        request = RecipeRequest(recipe_id, title, time.time())
        self.by_device[device] = request
        self._timers[device] = asyncio.get_running_loop().call_later(
            REPLY_WINDOW_SECONDS, self.update, device, "no_reply", request
        )
        self._notify()
        return request

    def update(self, device: str, status: str, expected: RecipeRequest) -> None:
        if device not in self._timers or self.by_device.get(device) is not expected:
            return
        expected.status = status
        if status not in PENDING_STATES:
            self._timers.pop(device).cancel()
        self._notify()

    def receive(self, frame: DeviceStatus) -> None:
        stamp = _event_seconds(frame.event_timestamp)
        self._observe_connection(frame, stamp)
        if frame.device_id not in self._timers or frame.app_connecting_id != self._companion_id:
            return
        request = self.by_device[frame.device_id]
        try:
            info = json.loads(frame.extra_info)
        except (TypeError, ValueError, RecursionError):
            return
        if not isinstance(info, dict) or info.get("command") != 2 or type(info.get("isAllowed")) is not bool:
            return
        rid = info.get("recipeID", info.get("recipeId"))
        if rid not in (None, 0, "0", "") and str(rid) != str(request.recipe_id):
            return
        # The recipe ID is reusable and there is no request nonce in this frame.
        # Even a matching title/ID can be replayed after reconnecting.
        if stamp < int(request.started) or stamp > time.time() + 1:
            return
        self.update(frame.device_id, "accepted" if info["isAllowed"] else "declined", request)

    def close(self) -> None:
        self.clear_connections()
        for _, pending in self._connecting.values():
            pending.set()
        for timer in self._timers.values():
            timer.cancel()
        self._timers.clear()
