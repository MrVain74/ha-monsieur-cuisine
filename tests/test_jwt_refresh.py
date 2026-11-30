"""A refused JWT refresh starts reauthentication; an outage during the refresh does not."""
import asyncio
import sys
from pathlib import Path

import pytest

sys.path.append(str(Path(__file__).resolve().parents[1] / "custom_components" / "monsieur_cuisine"))


def test_a_refused_jwt_refresh_is_the_client_auth_error_that_triggers_reauth(monkeypatch):
    from mcbridge import auth, client as module

    async def refuse(session, jwt):
        raise auth.McAuthError("JWT refresh failed: HTTP 401, code 401")

    monkeypatch.setattr(auth, "refresh_jwt", refuse)
    holder = module.JwtAuth(None, "old-token", "app-id")
    with pytest.raises(module.McAuthError) as refused:
        asyncio.run(holder._refresh())
    assert refused.value.status == 401


def test_an_outage_during_jwt_refresh_is_not_a_reauthentication(monkeypatch):
    from mcbridge import auth, client as module

    async def outage(session, jwt):
        raise auth.McAuthError("JWT refresh failed: HTTP 503, code None", 503)

    monkeypatch.setattr(auth, "refresh_jwt", outage)
    holder = module.JwtAuth(None, "old-token", "app-id")
    with pytest.raises(module.McApiError) as failed:
        asyncio.run(holder._refresh())
    assert not isinstance(failed.value, module.McAuthError) and failed.value.status == 503


class _Response:
    def __init__(self, status, body):
        self.status, self._body = status, body

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def json(self, content_type=None):
        if isinstance(self._body, str):
            import json
            return json.loads(self._body)
        return self._body


class _Session:
    def __init__(self, status, body):
        self.reply = _Response(status, body)

    def post(self, url, **kwargs):
        return self.reply


@pytest.mark.parametrize("status, body, refused", [
    (401, {"code": 401}, True), (403, {"code": 403}, True), (400, {"code": 90002}, True),
    (503, "<html>Service Unavailable</html>", False), (502, ["gateway"], False), (200, {"data": "nope"}, False),
])
def test_the_refresh_reply_decides_between_reauth_and_outage(status, body, refused):
    from mcbridge import client as module
    holder = module.JwtAuth(_Session(status, body), "old-token", "app-id")
    with pytest.raises(module.McApiError) as failed:
        asyncio.run(holder._refresh())
    assert isinstance(failed.value, module.McAuthError) is refused
    assert failed.value.status == status


def test_a_new_jwt_is_taken_from_either_reply_shape():
    from mcbridge import client as module
    for body in ({"jwt": "new"}, {"data": {"jwt": "new"}}):
        holder = module.JwtAuth(_Session(200, body), "old-token", "app-id")
        asyncio.run(holder._refresh())
        assert holder.jwt == "new"
