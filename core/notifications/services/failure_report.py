from datetime import datetime, timedelta

from django.utils import timezone

from core.notifications.constants import (
    CHANNEL_MANUAL,
    STATUS_FAILED,
    STATUS_PENDING,
    STATUS_UNDELIVERED,
)
from core.notifications.events import EVENTS
from core.notifications.models import NotificationDelivery
from core.notifications.services.notify import notification_notify

EVENT = "notifications.delivery.failures"


def notification_failure_report(*, now: datetime | None = None) -> int:
    """Tell the people who can retry deliveries how many failed in the last day, and how many
    legal notices wait in the manual queue. Nothing to report sends nothing. Returns how many were told.
    """
    from core.security.selectors import users_with_permission

    now = now or timezone.now()
    live = NotificationDelivery.objects.filter(deleted_at__isnull=True)
    failed = live.filter(
        status__in=[STATUS_FAILED, STATUS_UNDELIVERED],
        updated_at__gte=now - timedelta(days=1),
    ).count()
    manual = live.filter(channel=CHANNEL_MANUAL, status=STATUS_PENDING).count()
    if not failed and not manual:
        return 0
    day = timezone.localdate(now).isoformat()
    event = EVENTS[EVENT]
    recipients = list(users_with_permission(action="notifications:delivery:retry"))
    for user in recipients:
        notification_notify(
            user=user,
            category=event.category,
            event_code=EVENT,
            data={"day": day, "failed": str(failed), "manual": str(manual)},
            channels=list(event.channels),
            idempotency_key=f"{EVENT}:{day}:{user.id}",
        )
    return len(recipients)
