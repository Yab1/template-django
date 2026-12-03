from typing import Any

from django.db.models import QuerySet

from core.security.models.audit import SecurityAuditEvent

_LIST_FILTER_KEYS = frozenset({"action", "role_code", "actor_id", "target_user_id"})


def security_audit_event_list(*, filters: dict[str, Any] | None = None) -> QuerySet[SecurityAuditEvent]:
    raw = dict(filters or {})
    cleaned = {k: v for k, v in raw.items() if k in _LIST_FILTER_KEYS and v not in (None, "")}
    qs = SecurityAuditEvent.objects.select_related("actor", "target_user", "target_role").all()
    if "action" in cleaned:
        qs = qs.filter(action=cleaned["action"])
    if "role_code" in cleaned:
        qs = qs.filter(role_code=cleaned["role_code"])
    if "actor_id" in cleaned:
        qs = qs.filter(actor_id=cleaned["actor_id"])
    if "target_user_id" in cleaned:
        qs = qs.filter(target_user_id=cleaned["target_user_id"])
    return qs.order_by("-created_at")
