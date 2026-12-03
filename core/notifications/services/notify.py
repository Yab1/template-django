from __future__ import annotations

import logging
from uuid import UUID

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from core.notifications.adapters import channel_senders
from core.notifications.constants import (
    CATEGORIES,
    CHANNELS,
    CHANNEL_EMAIL,
    CHANNEL_IN_APP,
    STATUS_PENDING,
    STATUS_SKIPPED,
)
from core.notifications.models import NotificationDelivery
from core.notifications.services.gate import gate_delivery, send_time
from core.notifications.services.render import render_template
from core.users.models import User

logger = logging.getLogger(__name__)


def _kick_dispatch() -> None:
    """Ask a worker to send now, rather than waiting for the next beat run. Never blocks the request on a provider."""
    if not getattr(settings, "NOTIFICATION_DISPATCH_ENABLED", False):
        return
    from core.notifications.tasks import notification_dispatch_pending_task

    try:
        notification_dispatch_pending_task.delay()
    except Exception:
        logger.exception("Could not queue notification dispatch; the beat schedule will send the rows")


def _announce_skipped(row: NotificationDelivery) -> None:
    from core.notifications.services.dispatch import _announce_final

    _announce_final(row)


@transaction.atomic
def notification_notify(
    *,
    user: User | None = None,
    external_id: UUID | None = None,
    category: str,
    event_code: str,
    data: dict | None = None,
    channels: list[str] | None = None,
    idempotency_key: str | None = None,
    resource_type: str = "",
    resource_id: UUID | None = None,
    priority: str = "normal",
    locale: str | None = None,
) -> list[NotificationDelivery]:
    """Enqueue one delivery per channel. Dispatch runs after commit when enabled.

    ``user`` is the account the message is for. ``external_id`` stores another
    recipient id when there is one. ``locale`` defaults to English.

    A key already used returns its rows. A skipped one is checked again and
    queued once its channel can go, such as after a phone number is added.
    """
    if user is None:
        raise ValueError("A notification needs a user.")
    if category not in CATEGORIES:
        raise ValueError(f"Unknown notification category: {category}")
    payload = dict(data or {})
    key = (idempotency_key or "").strip() or None
    if key and len(key) > 128:
        raise ValueError("idempotency_key must be at most 128 characters")

    if channels is None:
        requested = [CHANNEL_IN_APP, CHANNEL_EMAIL]
    elif not channels:
        requested = list(CHANNELS)
    else:
        requested = list(channels)
    senders = channel_senders()
    locale = locale or "en"
    max_attempts = int(getattr(settings, "NOTIFICATION_MAX_ATTEMPTS", 5))
    now = timezone.now()
    created: list[NotificationDelivery] = []

    for channel in requested:
        if channel not in CHANNELS:
            raise ValueError(f"Unknown notification channel: {channel}")
        existing = (
            NotificationDelivery.objects.filter(idempotency_key=key, channel=channel, deleted_at__isnull=True).first()
            if key
            else None
        )
        if existing is not None:
            if existing.status == STATUS_SKIPPED:
                gate = gate_delivery(user=user, channel=channel, category=category, senders=senders)
                if not gate.skip:
                    existing.status = STATUS_PENDING
                    existing.destination = gate.destination or existing.destination
                    existing.last_error = ""
                    existing.next_attempt_at = send_time(channel=channel, category=category, when=now)
                    existing.save(
                        update_fields=["status", "destination", "last_error", "next_attempt_at", "updated_at"],
                    )
            created.append(existing)
            continue

        gate = gate_delivery(user=user, channel=channel, category=category, senders=senders)
        subject, body, body_format, template = render_template(
            event_code=event_code,
            channel=channel,
            category=category,
            locale=locale,
            data=payload,
        )
        destination = gate.destination or (str(user.id) if channel == CHANNEL_IN_APP and user is not None else "")
        status = STATUS_SKIPPED if gate.skip else STATUS_PENDING
        row = NotificationDelivery(
            user=user,
            external_id=external_id,
            channel=channel,
            category=category,
            template=template,
            destination=destination,
            subject=subject,
            body=body,
            format=body_format,
            status=status,
            max_attempts=max_attempts,
            next_attempt_at=None if gate.skip else send_time(channel=channel, category=category, when=now),
            last_error=gate.reason,
            idempotency_key=key,
            event_code=event_code,
            resource_type=resource_type,
            resource_id=resource_id,
            priority=priority,
        )
        row.full_clean()
        row.save()
        created.append(row)
        if row.status == STATUS_SKIPPED:
            transaction.on_commit(lambda row=row: _announce_skipped(row))

    transaction.on_commit(_kick_dispatch)
    return created
