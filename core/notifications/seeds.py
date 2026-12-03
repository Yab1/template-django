"""
The template text shipped for each catalog event: (subject, body) per language.

``seed_notification_templates`` copies these into ``NotificationTemplate`` rows
for each of the event's channels, only where no row exists, so ops edits stay.
"""

TEXTS: dict[str, dict[str, tuple[str, str]]] = {
    "user.created": {
        "en": ("Welcome", "Your account is ready. Sign in with {{ email }}."),
    },
    "notifications.delivery.failures": {
        "en": (
            "Messages that didn't go out",
            "Messages failed in the day to {{ day }}: {{ failed }}. Waiting in the manual queue: {{ manual }}.",
        ),
    },
}
