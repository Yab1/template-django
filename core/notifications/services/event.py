from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any
from uuid import UUID

from django.db import transaction

from core.notifications.events import EVENTS
from core.users.models import User

logger = logging.getLogger(__name__)


def notify_event(
    *,
    code: str,
    resource_type: str,
    resource_id: UUID,
    user_id: UUID | None,
    data: dict[str, Any],
    suffix: str = "",
    on_failure: Callable[[str], None] | None = None,
) -> None:
    """Queue the event's message for the user once the transaction commits.

    The catalog (``core.notifications.events``) picks the category and channels.
    Errors are logged, not raised. ``on_failure(reason)`` runs when nothing
    could be queued.
    """
    event = EVENTS[code]
    key = f"{code}:{resource_id}:{suffix}" if suffix else f"{code}:{resource_id}"

    def _fail(reason: str) -> None:
        if on_failure is None:
            return
        try:
            on_failure(reason)
        except Exception:
            logger.exception("on_failure hook failed for %s %s", code, resource_id)

    def _send() -> None:
        from core.notifications.services.notify import notification_notify

        try:
            user = User.objects.filter(pk=user_id).first() if user_id else None
            if user is None:
                logger.warning("No user to notify for %s %s", code, resource_id)
                _fail("no recipient: no user")
                return
            notification_notify(
                user=user,
                category=event.category,
                event_code=code,
                data=data,
                channels=list(event.channels),
                idempotency_key=key,
                resource_type=resource_type,
                resource_id=resource_id,
            )
        except Exception as exc:
            logger.exception("notification failed for %s %s", code, resource_id)
            _fail(f"could not queue the notification: {exc}"[:2000])

    transaction.on_commit(_send)
