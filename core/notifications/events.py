"""
The events that send messages.

Each event names its category and channels, and carries sample data: the
variables its templates may use. Saving a template checks it against the sample.
Services send with ``notify_event`` and never pick users or channels themselves.
Product apps add their own codes here.
"""

from dataclasses import dataclass

from core.notifications.constants import (
    CATEGORY_ALERT,
    CATEGORY_WELCOME,
    CHANNEL_EMAIL,
    CHANNEL_IN_APP,
)


@dataclass(frozen=True)
class Event:
    category: str
    channels: tuple[str, ...]
    sample: dict[str, str]


EVENTS: dict[str, Event] = {
    "user.created": Event(CATEGORY_WELCOME, (CHANNEL_IN_APP, CHANNEL_EMAIL), {"email": "user@example.com"}),
    "notifications.delivery.failures": Event(
        CATEGORY_ALERT,
        (CHANNEL_IN_APP, CHANNEL_EMAIL),
        {"day": "2026-11-13", "failed": "12", "manual": "2"},
    ),
}
