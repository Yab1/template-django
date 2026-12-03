from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404

from core.notifications.events import EVENTS
from core.notifications.models import NotificationTemplate
from core.notifications.seeds import TEXTS


@transaction.atomic
def notification_template_update(*, template_id: UUID, data: dict) -> NotificationTemplate:
    """Save the change as the next version and retire the current one. Returns the new version."""
    row = get_object_or_404(
        NotificationTemplate.objects.select_for_update(),
        pk=template_id,
        deleted_at__isnull=True,
    )
    latest = (
        NotificationTemplate.objects.filter(
            event_code=row.event_code,
            category=row.category,
            channel=row.channel,
            locale=row.locale,
            deleted_at__isnull=True,
        )
        .order_by("-version")
        .first()
    )
    if latest is None or latest.pk != row.pk:
        raise ValidationError({"template_id": "Only the latest version can be changed."})
    new = NotificationTemplate(
        event_code=row.event_code,
        category=row.category,
        channel=row.channel,
        locale=row.locale,
        version=row.version + 1,
        subject=row.subject,
        body=row.body,
        format=row.format,
        is_active=row.is_active,
    )
    for field in ("subject", "body", "format", "is_active"):
        if field in data and data[field] is not None:
            setattr(new, field, data[field])
    if row.is_active:
        row.is_active = False
        row.save(update_fields=["is_active", "updated_at"])
    new.full_clean()
    new.save()
    return new


def notification_templates_seed() -> int:
    """Create the shipped template for each catalog event, channel and language that has none.

    Never overwrites: a row edited or switched off by ops stays as it is.
    """
    created = 0
    for code, event in EVENTS.items():
        for locale, (subject, body) in TEXTS[code].items():
            for channel in event.channels:
                if NotificationTemplate.objects.filter(
                    event_code=code,
                    channel=channel,
                    locale=locale,
                    deleted_at__isnull=True,
                ).exists():
                    continue
                row = NotificationTemplate(
                    event_code=code,
                    category=event.category,
                    channel=channel,
                    locale=locale,
                    subject=subject,
                    body=body,
                )
                row.full_clean()
                row.save()
                created += 1
    return created
