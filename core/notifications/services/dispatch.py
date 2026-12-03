from __future__ import annotations

import logging
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from core.notifications.adapters import Outbound, channel_senders, realtime_publish
from core.notifications.constants import (
    CATEGORY_LEGAL_NOTICE,
    CHANNEL_EMAIL,
    CHANNEL_IN_APP,
    CHANNEL_MANUAL,
    CHANNEL_SMS,
    PRIORITY_HIGH,
    STATUS_DELIVERED,
    STATUS_FAILED,
    STATUS_PENDING,
    STATUS_SENDING,
    STATUS_SENT,
)
from core.notifications.models import NotificationAttempt, NotificationDelivery
from core.notifications.selectors.inbox import notification_unread_count
from core.notifications.services.gate import send_time
from core.notifications.signals import delivery_finalized

logger = logging.getLogger(__name__)


def _backoff_seconds(attempt: int) -> int:
    delays = (60, 600, 3600)
    if attempt <= 1:
        return delays[0]
    if attempt == 2:
        return delays[1]
    return delays[2]


def _delivery_payload(delivery: NotificationDelivery) -> dict:
    return {
        "id": str(delivery.id),
        "reference_id": delivery.reference_id,
        "user_id": str(delivery.user_id),
        "channel": delivery.channel,
        "category": delivery.category,
        "subject": delivery.subject,
        "body": delivery.body,
        "format": delivery.format,
        "status": delivery.status,
        "event_code": delivery.event_code,
        "resource_type": delivery.resource_type,
        "resource_id": str(delivery.resource_id) if delivery.resource_id else None,
        "priority": delivery.priority,
        "read_at": delivery.read_at.isoformat() if delivery.read_at else None,
        "created_at": delivery.created_at.isoformat() if delivery.created_at else None,
    }


def _push_in_app(delivery: NotificationDelivery) -> None:
    if delivery.channel != CHANNEL_IN_APP or delivery.status != STATUS_SENT:
        return
    unread = notification_unread_count(user=delivery.user)
    realtime_publish(
        user_id=delivery.user_id,
        payload={
            "type": "notification",
            "unread_count": unread,
            "delivery": _delivery_payload(delivery),
        },
    )


def _attachments(row: NotificationDelivery) -> tuple[tuple[str, bytes, str], ...]:
    """Email bodies are text. Product apps attach files themselves."""
    del row
    return ()


def _legal_notice_fallback(row: NotificationDelivery) -> None:
    """A legal notice that reached no one by SMS or email goes to the manual queue, for ops to deliver by hand.

    In-app doesn't count: the customer may never open the app.
    """
    if row.category != CATEGORY_LEGAL_NOTICE or row.channel == CHANNEL_MANUAL or not row.idempotency_key:
        return
    siblings = NotificationDelivery.objects.filter(idempotency_key=row.idempotency_key, deleted_at__isnull=True)
    if siblings.filter(
        Q(channel__in=[CHANNEL_SMS, CHANNEL_EMAIL], status__in=[STATUS_SENT, STATUS_DELIVERED])
        | Q(status__in=[STATUS_PENDING, STATUS_SENDING])
        | Q(channel=CHANNEL_MANUAL),
    ).exists():
        return
    NotificationDelivery.objects.get_or_create(
        idempotency_key=row.idempotency_key,
        channel=CHANNEL_MANUAL,
        defaults={
            "user": row.user,
            "external_id": row.external_id,
            "category": row.category,
            "subject": row.subject,
            "body": row.body,
            "format": row.format,
            "status": STATUS_PENDING,
            "priority": PRIORITY_HIGH,
            "last_error": "No SMS or email got through. Deliver it by hand, then mark it sent.",
            "event_code": row.event_code,
            "resource_type": row.resource_type,
            "resource_id": row.resource_id,
        },
    )
    logger.warning("Legal notice %s for user %s moved to the manual queue", row.event_code, row.user_id)


def _announce_final(row: NotificationDelivery) -> None:
    try:
        _legal_notice_fallback(row)
    except Exception:
        logger.exception("legal notice fallback failed for delivery id=%s", row.id)
    for receiver, result in delivery_finalized.send_robust(sender=NotificationDelivery, delivery=row):
        if isinstance(result, Exception):
            logger.error("delivery_finalized receiver %r failed for id=%s: %r", receiver, row.id, result)


def _claim_batch(*, size: int) -> list[NotificationDelivery]:
    """Lock due rows, mark them sending, and commit before any provider is called.

    Also reclaims rows left in "sending" by a worker that died after claiming:
    ``locked_until`` in the past, or no ``locked_until`` at all (rows claimed
    before the lock existed) and untouched for the lock period. Such a row may
    already have reached the provider, so a reclaim can send twice; it is logged.
    """
    now = timezone.now()
    lock = timedelta(seconds=int(getattr(settings, "NOTIFICATION_LOCK_SECONDS", 300)))
    lock_until = now + lock
    with transaction.atomic():
        rows = list(
            NotificationDelivery.objects.select_for_update(skip_locked=True)
            .filter(deleted_at__isnull=True)
            .filter(
                Q(status=STATUS_PENDING, next_attempt_at__lte=now)
                | Q(status=STATUS_SENDING, locked_until__lt=now)
                | Q(status=STATUS_SENDING, locked_until__isnull=True, updated_at__lt=now - lock),
            )
            .order_by("next_attempt_at", "created_at")[:size],
        )
        for row in rows:
            if row.status == STATUS_SENDING:
                logger.warning("Reclaiming stale notification id=%s channel=%s", row.id, row.channel)
            row.status = STATUS_SENDING
            row.locked_until = lock_until
            row.save(update_fields=["status", "locked_until", "updated_at"])
    return rows


def _record_sent(row: NotificationDelivery, *, attempt_no: int, provider_ref: str | None) -> None:
    with transaction.atomic():
        row.status = STATUS_SENT
        row.attempts = attempt_no
        row.last_error = ""
        row.provider_ref = provider_ref or ""
        row.next_attempt_at = None
        row.locked_until = None
        row.save(
            update_fields=[
                "status",
                "attempts",
                "last_error",
                "provider_ref",
                "next_attempt_at",
                "locked_until",
                "updated_at",
            ],
        )
        NotificationAttempt.objects.create(delivery=row, attempt=attempt_no, status=STATUS_SENT)


def _record_failed(row: NotificationDelivery, *, attempt_no: int, error: str, retry: bool) -> None:
    with transaction.atomic():
        row.attempts = attempt_no
        row.last_error = error[:2000]
        row.locked_until = None
        if retry and attempt_no < row.max_attempts:
            row.status = STATUS_PENDING
            row.next_attempt_at = send_time(
                channel=row.channel,
                category=row.category,
                when=timezone.now() + timedelta(seconds=_backoff_seconds(attempt_no)),
            )
        else:
            row.status = STATUS_FAILED
            row.next_attempt_at = None
        row.save(
            update_fields=[
                "status",
                "attempts",
                "last_error",
                "next_attempt_at",
                "locked_until",
                "updated_at",
            ],
        )
        NotificationAttempt.objects.create(
            delivery=row,
            attempt=attempt_no,
            status=STATUS_FAILED,
            error=row.last_error,
        )


def notification_dispatch_pending(*, batch_size: int | None = None) -> int:
    """Claim due rows, send each one outside any transaction, then record each result.

    Runs in the API process after enqueue, and from Celery. Claim, send and record
    are separate steps so that a failure while recording one row cannot roll back
    rows already handed to a provider, and no database transaction is held open
    while a provider is called.
    """
    if not getattr(settings, "NOTIFICATION_DISPATCH_ENABLED", False):
        return 0
    size = batch_size or int(getattr(settings, "NOTIFICATION_BATCH_SIZE", 25))
    senders = channel_senders()
    rows = _claim_batch(size=size)

    for row in rows:
        attempt_no = row.attempts + 1
        sender = senders.get(row.channel)
        if sender is None:
            _record_failed(row, attempt_no=attempt_no, error="channel disabled", retry=False)
            _announce_final(row)
            continue
        try:
            provider_ref = sender.send(
                outbound=Outbound(
                    to=row.destination,
                    subject=row.subject,
                    body=row.body,
                    format=row.format,
                    attachments=_attachments(row),
                ),
            )
        except Exception as exc:
            logger.exception("Notification send failed id=%s channel=%s", row.id, row.channel)
            _record_failed(row, attempt_no=attempt_no, error=str(exc), retry=True)
            if row.status == STATUS_FAILED:
                _announce_final(row)
            continue

        try:
            _record_sent(row, attempt_no=attempt_no, provider_ref=provider_ref)
            _announce_final(row)
        except Exception:
            # The provider accepted the message. Leave the row "sending" so it is
            # not retried at once; it is reclaimed only after locked_until passes.
            logger.exception("Notification sent but not recorded id=%s channel=%s", row.id, row.channel)
            continue

        try:
            _push_in_app(row)
        except Exception:
            logger.exception("Realtime push failed id=%s", row.id)
    return len(rows)
