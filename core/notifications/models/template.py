from django.core.exceptions import ValidationError
from django.db import models
from django.template import Template, TemplateSyntaxError
from django.template.base import Variable, VariableNode
from django.utils.translation import gettext_lazy as _

from core.common.mixins import ReferenceIdMixin, SoftDeleteMixin, VisibleMixin
from core.common.models import BaseModel
from core.notifications.constants import BodyFormat, Category, Channel


def _variables(template: Template) -> set[str]:
    names = set()
    for node in template.nodelist.get_nodes_by_type(VariableNode):
        var = node.filter_expression.var
        if isinstance(var, Variable) and var.lookups:
            names.add(var.lookups[0])
    return names


class NotificationTemplate(ReferenceIdMixin, VisibleMixin, SoftDeleteMixin, BaseModel):
    """Subject and body for one event on one channel in one language.

    A row with no ``event_code`` covers a whole category. Changing the text writes
    a new version and deactivates the old one, so each delivery keeps pointing at
    the exact template it was rendered from.
    """

    reference_id_prefix = "NTM"

    event_code = models.CharField(max_length=128, blank=True, default="", db_index=True)
    channel = models.CharField(max_length=32, choices=Channel.choices)
    category = models.CharField(max_length=32, choices=Category.choices)
    locale = models.CharField(max_length=16, default="en")
    version = models.PositiveIntegerField(default=1)
    subject = models.CharField(max_length=255)
    body = models.TextField()
    format = models.CharField(max_length=16, choices=BodyFormat.choices, default=BodyFormat.TEXT)
    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name = _("Notification template")
        verbose_name_plural = _("Notification templates")
        ordering = ["event_code", "channel", "locale", "-version"]
        constraints = [
            models.UniqueConstraint(
                fields=["event_code", "channel", "locale"],
                condition=models.Q(is_active=True, deleted_at__isnull=True) & ~models.Q(event_code=""),
                name="notifications_template_event_active_unique",
            ),
            models.UniqueConstraint(
                fields=["category", "channel", "locale"],
                condition=models.Q(is_active=True, deleted_at__isnull=True, event_code=""),
                name="notifications_template_category_active_unique",
            ),
            models.UniqueConstraint(
                fields=["event_code", "category", "channel", "locale", "version"],
                condition=models.Q(deleted_at__isnull=True),
                name="notifications_template_version_unique",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.event_code or self.category}/{self.channel}/{self.locale} v{self.version}"

    def clean(self) -> None:
        """Reject an unknown event, a template that doesn't parse, or a variable the event never sends."""
        super().clean()
        from core.notifications.events import EVENTS

        event = EVENTS.get(self.event_code)
        if self.event_code and event is None:
            raise ValidationError({"event_code": "Unknown event."})
        errors = {}
        for name in ("subject", "body"):
            try:
                template = Template(getattr(self, name))
            except TemplateSyntaxError as exc:
                errors[name] = str(exc)
                continue
            unknown = sorted(_variables(template) - set(event.sample)) if event else []
            if unknown:
                errors[name] = f"{self.event_code} does not send: {', '.join(unknown)}."
        if errors:
            raise ValidationError(errors)
