"""Asynchroner Client für die (inoffizielle) Tecpal-Cloud des Monsieur Cuisine.

Inoffiziell, keine Verbindung zu Lidl oder Tecpal. Nur für das eigene Konto,
schonende Abstände zwischen den Aufrufen.

Stand der Verifikation (11.10.2026):
  ✔ Pfade und Formate aller Methoden (Website-Proxy bzw. App-Mitschnitt)
  ✔ Token-Erneuerung POST /sso/token (grant_type=refresh_token)
  ✘ Erstanmeldung mit E-Mail/Passwort – noch nicht mitgeschnitten
  ✘ Welcher Token im Authorization-Header steht (Access-Token oder App-JWT)
"""
from __future__ import annotations

import asyncio
import logging
import time
import uuid
from typing import Any, Awaitable, Callable

import aiohttp

from .payload import STATUS_PRIVATE
from .smart import connect_request, open_recipe_request, pairing_request

_LOGGER = logging.getLogger(__name__)

API_BASE = "https://mc-api.tecpal.com"
CLIENT_ID = "monsieurcuisineappcompanionclient"
USER_AGENT = "ha-monsieur-cuisine (inoffiziell)"
# The Android companion app 1.4.3 (build 10040315) adds these to every request in its
# OkHttp interceptor; without them its routes answer code 90002 "Invalid request header".
COMPANION_APP_HEADERS = {"Device-Type": "android", "AppMinorVersion": "10040315"}
MIN_INTERVAL_S = 1.0
_DEVICE_COMMAND_PATH = "iot/v1/sendCommand"


class McApiError(Exception):
    def __init__(self, status: int, code: Any = None, message: str = "", data: Any = None):
        super().__init__(f"HTTP {status} code={code}: {message} {data or ''}".strip())
        self.status, self.code, self.message, self.data = status, code, message, data


def rejection_note(body: Any, *credentials: Any) -> str:
    """The vendor's short reason for a refused Smart request, without credentials."""
    note = body.get("message") if isinstance(body, dict) else None
    if not isinstance(note, str) or not note.strip():
        return "Smart request rejected"
    if any(isinstance(item, str) and item and item in note for item in credentials):
        return "Smart request rejected"
    return " ".join(note.split())[:120]


class McAuthError(McApiError):
    """Anmeldung ungültig oder abgelaufen."""


class TokenAuth:
    """Hält Access- und Refresh-Token und erneuert sie bei Bedarf.

    Achtung: Der Refresh-Token wird bei jeder Erneuerung ausgetauscht; der alte
    ist danach ungültig. on_refresh muss den neuen dauerhaft speichern.
    """

    def __init__(self, session: aiohttp.ClientSession, refresh_token: str,
                 on_refresh: Callable[[str], Awaitable[None] | None] | None = None,
                 access_token: str | None = None, expires_at: float = 0):
        self._session = session
        self.refresh_token = refresh_token
        self.access_token = access_token
        self.expires_at = expires_at
        self._on_refresh = on_refresh
        self._lock = asyncio.Lock()

    async def token(self) -> str:
        async with self._lock:
            if not self.access_token or time.time() > self.expires_at - 300:
                await self._refresh()
            return self.access_token  # type: ignore[return-value]

    async def _refresh(self) -> None:
        data = {"refresh_token": self.refresh_token, "client_id": CLIENT_ID, "grant_type": "refresh_token"}
        async with self._session.post(f"{API_BASE}/sso/token", data=data,
                                      headers={"user-agent": USER_AGENT}) as resp:
            body = await resp.json(content_type=None)
            if resp.status != 200 or "access_token" not in body:
                raise McAuthError(resp.status, body.get("error"), "Token-Erneuerung fehlgeschlagen")
        self.access_token = body["access_token"]
        self.expires_at = time.time() + int(body.get("expires_in", 3600))
        self.refresh_token = body.get("refresh_token", self.refresh_token)
        if self._on_refresh:
            res = self._on_refresh(self.refresh_token)
            if asyncio.iscoroutine(res):
                await res


class JwtAuth:
    """Hält den Tecpal-JWT (aus dem Lidl-Login) und frischt ihn bei Bedarf auf.

    Der JWT gilt nur ~1 h. Er wird über POST /api/v1/token/refresh erneuert
    (klappt laut Mitschnitt auch nach Ablauf). on_refresh speichert den neuen
    JWT dauerhaft im Config-Entry.
    """

    def __init__(self, session: aiohttp.ClientSession, jwt: str, companion_app_id: str,
                 on_refresh: Callable[[str], Awaitable[None] | None] | None = None,
                 user_id: Any = None):
        self._session = session
        self.jwt = jwt
        self.access_token = jwt  # McClient setzt das bei 401 auf None → erzwingt Refresh
        self.companion_app_id = companion_app_id
        self.user_id = user_id
        self._on_refresh = on_refresh
        self._lock = asyncio.Lock()

    async def token(self) -> str:
        async with self._lock:
            if not self.access_token:
                await self._refresh()
            return self.access_token  # type: ignore[return-value]

    async def _refresh(self) -> None:
        from .auth import McAuthError as RefreshError, refresh_jwt
        try:
            new = await refresh_jwt(self._session, self.jwt)
        except RefreshError as err:
            # A refused session (400/401/403) asks for reauthentication; an outage stays a temporary error.
            status = getattr(err, "status", None)
            if status in (None, 400, 401, 403):
                raise McAuthError(status or 401, None, "JWT refresh refused") from err
            raise McApiError(status, None, "JWT refresh failed") from err
        self.jwt = new
        self.access_token = new
        if self._on_refresh:
            res = self._on_refresh(new)
            if asyncio.iscoroutine(res):
                await res


class McClient:
    def __init__(self, session: aiohttp.ClientSession, auth: "TokenAuth | JwtAuth", language: str = "de-DE"):
        self._session = session
        self._auth = auth
        self.language = language
        self._last_call = 0.0

    async def _request(self, method: str, path: str, *, params: dict | None = None,
                       json: Any = None, retry_auth: bool = True,
                       command_token: str | None = None, extra_headers: dict[str, str] | None = None) -> Any:
        wait = MIN_INTERVAL_S - (time.monotonic() - self._last_call)
        if wait > 0:
            await asyncio.sleep(wait)
        self._last_call = time.monotonic()
        headers = {
            "authorization": f"Bearer {await self._auth.token()}",
            "accept-language": self.language,
            "x-request-id": str(uuid.uuid4()),
            "content-type": "application/json",
            "user-agent": USER_AGENT,
            **(extra_headers or {}),
        }
        device_command = path == _DEVICE_COMMAND_PATH
        if command_token is not None:
            if not device_command:
                raise ValueError("A device token is only valid for a Smart request")
            headers["X-Command-Token"] = command_token
        request_options = {"allow_redirects": False, "timeout": aiohttp.ClientTimeout(total=12)} if device_command else {}
        async with self._session.request(method, f"{API_BASE}/{path.lstrip('/')}", params=params,
                                         json=json, headers=headers, **request_options) as resp:
            if device_command:
                # A lost response can follow a delivered prompt. Never resend here,
                # follow redirects or propagate bodies containing pairing credentials.
                if resp.status >= 500 or resp.status == 408:
                    raise ValueError("Smart request delivery is unknown")
                try:
                    body = await resp.json(content_type=None)
                except (ValueError, UnicodeError):
                    body = None
                code = body.get("code") if isinstance(body, dict) else None
                sent = json if isinstance(json, dict) else {}
                note = rejection_note(body, command_token, sent.get("DeviceId"), sent.get("CompanionAppId"))
                if not 200 <= resp.status < 300:
                    raise McApiError(resp.status, code if type(code) is int else None, note)
                if type(code) is not int:
                    raise ValueError("Unrecognized Smart response")
                if code != 0:
                    raise McApiError(resp.status, code, note)
                return body.get("data")
            body = await resp.json(content_type=None)
        if resp.status == 401 and retry_auth:
            self._auth.access_token = None
            return await self._request(method, path, params=params, json=json, retry_auth=False,
                                       extra_headers=extra_headers)
        if resp.status >= 400 or (isinstance(body, dict) and body.get("code") not in (0, None)):
            err = McAuthError if resp.status in (401, 403) else McApiError
            raise err(resp.status, body.get("code") if isinstance(body, dict) else None,
                      body.get("message", "") if isinstance(body, dict) else str(body),
                      body.get("data") if isinstance(body, dict) else None)
        return body.get("data") if isinstance(body, dict) and "data" in body else body

    # --- Gerät --------------------------------------------------------------
    async def get_devices(self) -> list[dict[str, Any]]:
        data = await self._request("GET", "api/v1/users/devices")
        return data.get("devices", [])

    async def pair_smart(self, code: dict[str, str]) -> str:
        """Submit a fresh, physically scanned challenge for this account's Smart."""
        device_id = code["deviceID"]
        if not any(d.get("id") == device_id and d.get("modelName") == "MC3.0"
                   for d in await self.get_devices()):
            raise ValueError("The scanned Smart does not belong to this account")
        reply = await self._request("POST", _DEVICE_COMMAND_PATH,
                                    json=pairing_request(code, self._auth.companion_app_id))
        if not isinstance(reply, dict) or reply.get("DeviceId") != device_id:
            raise ValueError("Pairing response did not identify the scanned Smart")
        token = reply.get("IotCommandToken")
        if not isinstance(token, str) or not token or not token.isascii() or not token.isprintable():
            raise ValueError("Pairing response did not contain a usable device credential")
        return token

    async def connect_smart(self, device_id: str, token: str) -> None:
        """Request the paired Smart's active companion connection once."""
        await self._request("POST", _DEVICE_COMMAND_PATH, command_token=token,
                            json=connect_request(device_id, self._auth.companion_app_id))

    async def open_recipe(self, device_id: str, token: str, recipe_id: int, title: str) -> None:
        """Request one recipe confirmation on the Smart."""
        await self._request("POST", _DEVICE_COMMAND_PATH, command_token=token,
                            json=open_recipe_request(device_id, self._auth.companion_app_id,
                                                     recipe_id, title, self.language))

    # --- Eigene Rezepte -----------------------------------------------------
    async def list_own_recipes(self, page: int = 1, size: int = 50, query: str = "") -> dict[str, Any]:
        params = {"size": size, "page": page, "sortBy[0][field]": "lastUpdated",
                  "sortBy[0][direction]": "DESC", "q": query}
        return await self._request("GET", "api/v3/auth/user/recipes", params=params)

    def localized(self, language):
        """A separate reader using the same account without changing its active locale."""
        return McClient(self._session, self._auth, language=language)

    async def search_catalog(self, query, page):
        return await self._request("GET", f"api/v1/recipes/search/page/{page}/size/30", params={"q": query})

    async def favorite_recipes(self):
        cached = getattr(self, "_favorites", None)
        if cached and time.monotonic() - cached[0] < 120:
            return cached[1]
        # The route of the manufacturer's favourites page answered this client with HTTP 422 for
        # its sortBy parameters and HTTP 500 without them, the companion app's route with
        # HTTP 400, code 90002 "Invalid request header" (30 November 2026). The first route
        # that answers is used. After a failure the next attempt waits ten minutes, so a
        # search is not slowed by two refused requests each time.
        failed = getattr(self, "_favorites_failed", None)
        if failed and time.monotonic() - failed[0] < 600:
            raise failed[1]
        failure: Exception = ValueError("Unknown bookmarks format")
        for route, extra in (("api/v2/bookmarks/recipe/details", None),
                             ("api/v2/bookmarks/details", COMPANION_APP_HEADERS)):
            rows = []
            page = 1
            try:
                while True:
                    data = await self._request("GET", f"{route}/page/{page}/size/12", extra_headers=extra)
                    batch = data.get("bookmarks", data.get("recipes")) if isinstance(data, dict) else None
                    if not isinstance(batch, list):
                        raise ValueError("Unknown bookmarks format")
                    rows.extend(r.get("recipe", r) for r in batch)
                    if not batch or page >= data.get("totalPage", (data.get("total", len(rows)) + 11) // 12):
                        break
                    page += 1
            except (McApiError, ValueError) as err:
                reason = f"HTTP {err.status}, code {err.code}, {err.message}" if isinstance(err, McApiError) else str(err)
                _LOGGER.warning("Favourites route %s is unavailable: %s", route, reason)
                failure = err
                continue
            self._favorites = (time.monotonic(), rows)
            return rows
        self._favorites_failed = (time.monotonic(), failure)
        raise failure

    async def get_recipe(self, recipe_id: int) -> dict[str, Any]:
        """Ein Rezept aus dem Katalog samt Schritten.

        Muss **api/v2** sein: ``api/v1/recipes/{id}`` liefert ``servingSizes``
        nur mit ``amount`` und ``id``, also ohne Schritte. Die Sprache steuert
        der ``accept-language``-Kopf, den ``_request`` setzt.
        """
        return (await self._request("GET", f"api/v2/recipes/{recipe_id}"))["recipe"]

    async def get_own_recipe(self, recipe_id: int) -> dict[str, Any]:
        return (await self._request("GET", f"api/v3/auth/user/recipes/{recipe_id}"))["recipe"]

    async def get_recipe_for_display(self, recipe_id: int) -> dict[str, Any]:
        """Resolve a catalogue recipe or a privately published recipe owned by this account."""
        try:
            return await self.get_recipe(recipe_id)
        except McApiError as err:
            # The catalogue returns this exact response for a privately published recipe.
            if (err.status, err.code) != (409, 40002):
                raise

        recipe = await self.get_own_recipe(recipe_id)
        if recipe.get("status") != STATUS_PRIVATE:
            raise ValueError("The personal recipe must be saved privately to open on the Smart")
        return recipe

    async def upload_cover(self, image: bytes, role: str) -> int:
        ticket = await self._request("POST", "api/v1/media/image/upload-url",
                                     json={"fileName": f"{uuid.uuid4().hex}_{role}.jpg", "mimeType": "image/jpeg"})
        url = ticket["url"]
        if not isinstance(url, str) or not url.startswith("https://") or not ticket.get("mediaId"):
            raise ValueError("Invalid image upload ticket")
        headers = {**(ticket.get("extraHeaders") or {}), "Content-Type": "image/jpeg"}
        async with self._session.put(url, data=image, headers=headers, allow_redirects=False,
                                     timeout=aiohttp.ClientTimeout(total=25)) as response:
            if not 200 <= response.status < 300:
                raise ValueError("Cover upload failed")
        return ticket["mediaId"]

    async def create_recipe(self, payload: dict[str, Any]) -> dict[str, Any]:
        return (await self._request("POST", "api/v3/auth/user/recipes/", json=payload))["recipe"]

    async def update_recipe(self, recipe_id: int, payload: dict[str, Any]) -> dict[str, Any]:
        return (await self._request("PUT", f"api/v3/auth/user/recipes/{recipe_id}", json=payload))["recipe"]

    # --- Konto --------------------------------------------------------------
    # Writing the shopping list uses the companion app's plain routes (Android app 1.4.3,
    # ShoppingListApi: postTickItem, postTickCustomItem, deleteCustomItem,
    # deleteFromShoppingList, deleteAllShoppingList). Tick bodies are {"isTicked": bool}.
    async def tick_shopping_row(self, recipe_item_id: int, row_id: int, ticked: bool) -> None:
        await self._request("PATCH", f"api/v1/users/shoppingList/recipes/{int(recipe_item_id)}/ingredients/{int(row_id)}",
                            json={"isTicked": bool(ticked)})

    async def tick_custom_item(self, item_id: int, ticked: bool) -> None:
        await self._request("PATCH", f"api/v1/users/shoppingList/customItems/{int(item_id)}", json={"isTicked": bool(ticked)})

    async def delete_custom_item(self, item_id: int) -> None:
        await self._request("DELETE", f"api/v1/users/shoppingList/customItems/{int(item_id)}")

    async def remove_shopping_recipe(self, recipe_item_id: int) -> None:
        await self._request("DELETE", f"api/v1/users/shoppingList/recipes/{int(recipe_item_id)}")

    async def clear_shopping_list(self) -> None:
        await self._request("DELETE", "api/v1/users/shoppingList")

    async def get_shopping_list(self) -> dict:
        data = await self._request("GET", "api/v1/users/shoppingList")
        keys = ("shoppingListRecipes", "shoppingListCustomItems")
        if (not isinstance(data, dict) or not any(key in data for key in keys)
                or any(not isinstance(data.get(key, []), list) for key in keys)):
            raise McApiError(200, message="Unexpected shopping list response")
        return data

    async def get_weekly_planner(self, start_ts: int, end_ts: int) -> dict:
        data = await self._request("GET", f"api/v1/users/weeklyPlanner/detail/{start_ts}/{end_ts}")
        if not isinstance(data, dict) or not isinstance(data.get("weeklyPlanner"), list):
            raise McApiError(200, message="Unexpected weekly planner response")
        return data
