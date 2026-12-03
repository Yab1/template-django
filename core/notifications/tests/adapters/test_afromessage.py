import httpx
import pytest

from core.notifications.adapters import afromessage
from core.notifications.adapters.afromessage import AfroMessageError, AfroMessageSender
from core.notifications.adapters.base import Outbound


def _patch_transport(monkeypatch, handler):
    real_client = httpx.Client

    def client_factory(*args, **kwargs):
        kwargs["transport"] = httpx.MockTransport(handler)
        return real_client(*args, **kwargs)

    monkeypatch.setattr(afromessage.httpx, "Client", client_factory)


def _outbound():
    return Outbound(to="251911000000", subject="", body="Your code is 123456", format="text")


def test_success_returns_message_id(monkeypatch):
    seen = {}

    def handler(request):
        seen["auth"] = request.headers["Authorization"]
        return httpx.Response(
            200,
            json={"acknowledge": "success", "response": {"code": "202", "message_id": "abc-123"}},
        )

    _patch_transport(monkeypatch, handler)

    ref = AfroMessageSender(token="t0k", url="https://afro.test/api/send").send(outbound=_outbound())

    assert ref == "abc-123"
    assert seen["auth"] == "Bearer t0k"


def test_success_without_message_id_returns_none(monkeypatch):
    _patch_transport(monkeypatch, lambda r: httpx.Response(200, json={"acknowledge": "success", "response": {}}))

    assert AfroMessageSender(token="t", url="https://afro.test/api/send").send(outbound=_outbound()) is None


def test_error_acknowledge_with_http_200_raises(monkeypatch):
    _patch_transport(
        monkeypatch,
        lambda r: httpx.Response(200, json={"acknowledge": "error", "response": {"errors": ["Invalid sender"]}}),
    )

    with pytest.raises(AfroMessageError, match="Invalid sender"):
        AfroMessageSender(token="t", url="https://afro.test/api/send").send(outbound=_outbound())


def test_non_json_body_raises(monkeypatch):
    _patch_transport(monkeypatch, lambda r: httpx.Response(200, text="<html>gateway</html>"))

    with pytest.raises(AfroMessageError, match="non-JSON"):
        AfroMessageSender(token="t", url="https://afro.test/api/send").send(outbound=_outbound())


def test_http_error_raises(monkeypatch):
    _patch_transport(monkeypatch, lambda r: httpx.Response(401, json={"acknowledge": "error"}))

    with pytest.raises(httpx.HTTPStatusError):
        AfroMessageSender(token="t", url="https://afro.test/api/send").send(outbound=_outbound())


def test_missing_token_raises_instead_of_reporting_sent(settings):
    settings.AFRO_MESSAGE_ACCESS_TOKEN = ""

    with pytest.raises(AfroMessageError, match="not configured"):
        AfroMessageSender(url="https://afro.test/api/send").send(outbound=_outbound())
