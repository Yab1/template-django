import logging

from django.db.models import Q
from django.template import Context, Template
from django.utils.html import escape

from core.notifications.constants import CHANNEL_EMAIL, FORMAT_HTML, FORMAT_TEXT
from core.notifications.models import NotificationTemplate

logger = logging.getLogger(__name__)


def _fallback(*, channel: str, category: str, data: dict) -> tuple[str, str, str, None]:
    message = str(data.get("message") or "You have a new notification.")
    subject = str(data.get("subject") or category.replace("_", " ").title())
    if channel == CHANNEL_EMAIL:
        return subject, f"<p>{escape(message)}</p>", FORMAT_HTML, None
    return subject, message, FORMAT_TEXT, None


def render_template(
    *,
    event_code: str,
    channel: str,
    category: str,
    locale: str,
    data: dict,
) -> tuple[str, str, str, NotificationTemplate | None]:
    """Use the event's template in ``locale``, else in English, else the category's, else plain text."""
    locales = [locale, "en"] if locale != "en" else ["en"]
    rows = NotificationTemplate.objects.filter(
        Q(event_code=event_code) | Q(event_code="", category=category),
        channel=channel,
        locale__in=locales,
        is_active=True,
        deleted_at__isnull=True,
    )
    row = min(rows, key=lambda r: (r.event_code != event_code, locales.index(r.locale)), default=None)
    if row is None:
        logger.warning("No %s template for %s in %s", channel, event_code, locale)
        return _fallback(channel=channel, category=category, data=data)
    context = Context(
        {str(k): "" if v is None else str(v) for k, v in data.items()},
        autoescape=row.format == FORMAT_HTML,
    )
    return Template(row.subject).render(context), Template(row.body).render(context), row.format, row
