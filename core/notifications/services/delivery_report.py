import logging

from django.db import transaction

from core.notifications.constants import (
    CHANNEL_SMS,
    STATUS_DELIVERED,
    STATUS_SENT,
    STATUS_UNDELIVERED,
)
from core.notifications.models import NotificationDelivery

logger = logging.getLogger(__name__)

# ponytail: AfroMessage doesn't publish its report values. These are the usual ones;
# anything else is logged and ignored. Check a real report on staging and extend.
_DELIVERED = frozenset({"delivered", "delivrd"})
_UNDELIVERED = frozenset({"undelivered", "undeliv", "failed", "rejected", "expired"})


def notification_delivery_report(*, provider_ref: str, status: str) -> NotificationDelivery | None:
    """Record the SMS provider's report on the message it accepted as ``provider_ref``.

    A sent SMS becomes delivered or undelivered; a late "delivered" also clears an
    earlier "undelivered". Unknown messages and statuses change nothing.
    """
    value = status.strip().lower()
    new = STATUS_DELIVERED if value in _DELIVERED else STATUS_UNDELIVERED if value in _UNDELIVERED else None
    if new is None or not provider_ref:
        logger.info("Delivery report ignored: provider_ref=%r status=%r", provider_ref, status)
        return None
    with transaction.atomic():
        row = (
            NotificationDelivery.objects.select_for_update()
            .filter(provider_ref=provider_ref, channel=CHANNEL_SMS, deleted_at__isnull=True)
            .first()
        )
        allowed = {STATUS_SENT, STATUS_UNDELIVERED} if new == STATUS_DELIVERED else {STATUS_SENT}
        if row is None or row.status not in allowed:
            return row
        row.status = new
        row.last_error = "" if new == STATUS_DELIVERED else f"Provider reported: {status.strip()}"[:2000]
        row.save(update_fields=["status", "last_error", "updated_at"])
    from core.notifications.services.dispatch import _announce_final

    _announce_final(row)
    return row
