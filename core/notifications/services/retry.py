from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from core.notifications.constants import CHANNEL_MANUAL, STATUS_FAILED, STATUS_PENDING, STATUS_SENT
from core.notifications.models import NotificationAttempt, NotificationDelivery
from core.notifications.selectors.delivery import notification_delivery_get
from core.notifications.services.gate import send_time
from core.users.models import User


@transaction.atomic
def notification_delivery_retry(*, delivery_id: UUID) -> NotificationDelivery:
    row = notification_delivery_get(delivery_id=delivery_id)
    if row.status != STATUS_FAILED:
        raise ValidationError("Only failed deliveries can be retried.")
    row.status = STATUS_PENDING
    row.next_attempt_at = send_time(channel=row.channel, category=row.category, when=timezone.now())
    row.last_error = ""
    row.locked_until = None
    row.save(update_fields=["status", "next_attempt_at", "last_error", "locked_until", "updated_at"])
    from core.notifications.services.notify import _kick_dispatch

    transaction.on_commit(_kick_dispatch)
    return row


@transaction.atomic
def notification_delivery_mark_sent(*, delivery_id: UUID, actor: User, note: str) -> NotificationDelivery:
    """Record that ops delivered a manual-queue message by hand. ``note`` says how (post, phone, in person)."""
    row = NotificationDelivery.objects.select_for_update().filter(pk=delivery_id, deleted_at__isnull=True).first()
    if row is None:
        from django.http import Http404

        raise Http404("Notification delivery not found.")
    if row.channel != CHANNEL_MANUAL or row.status != STATUS_PENDING:
        raise ValidationError("Only a pending manual delivery can be marked sent.")
    row.status = STATUS_SENT
    row.attempts += 1
    row.last_error = ""
    row.provider_ref = note.strip()[:255]
    row.metadata = {**(row.metadata or {}), "marked_sent_by": str(actor.id)}
    row.save(update_fields=["status", "attempts", "last_error", "provider_ref", "metadata", "updated_at"])
    NotificationAttempt.objects.create(delivery=row, attempt=row.attempts, status=STATUS_SENT)
    from core.notifications.services.dispatch import _announce_final

    transaction.on_commit(lambda: _announce_final(row))
    return row
