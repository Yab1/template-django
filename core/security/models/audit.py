from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

from core.common.models import BaseModel


class SecurityAuditEvent(BaseModel):
    """Append-only audit trail for security-critical actions: role updates, assignments, revokes."""

    class Action(models.TextChoices):
        ROLE_CREATED = "role_created", _("Role created")
        ROLE_UPDATED = "role_updated", _("Role updated")
        ROLE_DELETED = "role_deleted", _("Role deleted")
        USER_ROLE_ASSIGNED = "user_role_assigned", _("User role assigned")
        USER_ROLE_REVOKED = "user_role_revoked", _("User role revoked")

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="security_audit_events_authored",
    )
    action = models.CharField(max_length=32, choices=Action.choices, db_index=True)
    target_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="security_audit_events_received",
    )
    target_role = models.ForeignKey(
        "security.Role",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_events",
    )
    role_code = models.CharField(max_length=64, blank=True, default="", db_index=True)
    added_codes = models.JSONField(default=list, blank=True)
    removed_codes = models.JSONField(default=list, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    request_id = models.CharField(max_length=64, blank=True, default="")
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        verbose_name = _("Security audit event")
        verbose_name_plural = _("Security audit events")
        ordering = ["-created_at"]

    def __str__(self) -> str:
        actor_name = getattr(self.actor, "email", "system")
        return f"{self.action} by {actor_name} on {self.role_code or self.target_user_id}"
