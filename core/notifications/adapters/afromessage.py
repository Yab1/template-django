import httpx
from django.conf import settings

from core.notifications.adapters.base import Outbound


class AfroMessageError(RuntimeError):
    """AfroMessage refused or could not accept the message."""


class AfroMessageSender:
    """AfroMessage SMS provider adapter.

    AfroMessage can answer HTTP 200 with ``{"acknowledge": "error", ...}``, so the
    body decides success, not only the status code. On success the message id
    from ``response.message_id`` is returned and stored as ``provider_ref``.
    """

    def __init__(
        self,
        *,
        token: str = "",
        url: str = "",
        identifier_id: str = "",
        sender_name: str = "",
        callback: str = "",
    ) -> None:
        self.token = token or getattr(settings, "AFRO_MESSAGE_ACCESS_TOKEN", "")
        self.url = url or getattr(settings, "AFRO_MESSAGE_BASE_URL", "https://api.afromessage.com/api/send")
        self.identifier_id = identifier_id or getattr(settings, "AFRO_MESSAGE_IDENTIFIER_ID", "")
        self.sender_name = sender_name or getattr(settings, "AFRO_MESSAGE_SENDER_NAME", "")
        self.callback = callback or getattr(settings, "AFRO_MESSAGE_CALLBACK_URL", "")

    def send(self, *, outbound: Outbound) -> str | None:
        if not self.token:
            # Returning normally here would mark the delivery as sent.
            raise AfroMessageError("AfroMessage access token is not configured")
        headers = {
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json",
        }
        payload = {
            "to": outbound.to,
            "message": outbound.body,
        }
        if self.sender_name:
            payload["sender"] = self.sender_name
        if self.identifier_id:
            payload["identifier_id"] = self.identifier_id
        if self.callback:
            payload["callback"] = self.callback

        with httpx.Client(timeout=10.0) as client:
            response = client.post(self.url, json=payload, headers=headers)
            response.raise_for_status()

        try:
            body = response.json()
        except ValueError as exc:
            raise AfroMessageError(f"AfroMessage returned a non-JSON body: {response.text[:200]}") from exc

        if not isinstance(body, dict) or body.get("acknowledge") != "success":
            detail = body.get("response") if isinstance(body, dict) else body
            raise AfroMessageError(f"AfroMessage rejected the message: {str(detail)[:500]}")

        result = body.get("response")
        if isinstance(result, dict):
            message_id = result.get("message_id")
            if message_id:
                return str(message_id)
        return None
