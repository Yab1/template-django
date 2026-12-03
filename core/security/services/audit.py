from typing import Any

from core.security.models.audit import SecurityAuditEvent
from core.security.models.role import Role
from core.users.models import User


def record_security_audit_event(
    *,
    action: str,
    actor: User | None = None,
    target_user: User | None = None,
    target_role: Role | None = None,
    role_code: str = "",
    added_codes: list[str] | None = None,
    removed_codes: list[str] | None = None,
    ip_address: str | None = None,
    request_id: str = "",
    metadata: dict[str, Any] | None = None,
) -> SecurityAuditEvent:
    return SecurityAuditEvent.objects.create(
        action=action,
        actor=actor,
        target_user=target_user,
        target_role=target_role,
        role_code=role_code or (target_role.code if target_role else ""),
        added_codes=added_codes or [],
        removed_codes=removed_codes or [],
        ip_address=ip_address,
        request_id=request_id,
        metadata=metadata or {},
    )
