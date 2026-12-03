from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction

from core.security.models import Permission, Role, SecurityAuditEvent
from core.security.selectors.role import role_get
from core.security.services.audit import record_security_audit_event
from core.security.services.check import user_permission_codes
from core.security.services.permission import ensure_permissions_synced
from core.users.models import User

_ROLE_UPDATE_FIELDS = frozenset({"name", "description", "is_visible", "metadata"})


def _permissions_for_codes(*, permission_codes: list[str]) -> list[Permission]:
    ensure_permissions_synced()
    codes = [code.strip() for code in permission_codes if code and code.strip()]
    if not codes:
        return []
    rows = list(Permission.objects.filter(code__in=codes))
    found = {row.code for row in rows}
    missing = [code for code in codes if code not in found]
    if missing:
        raise ValidationError({"permission_codes": f"Unknown permission codes: {', '.join(missing)}."})
    return rows


@transaction.atomic
def role_create(
    *,
    code: str,
    name: str,
    description: str = "",
    permission_codes: list[str] | None = None,
    is_protected: bool = False,
    actor: User | None = None,
) -> Role:
    if is_protected and actor is not None and not getattr(actor, "is_superuser", False):
        raise ValidationError({"is_protected": "Only a superuser can create a protected role."})

    cleaned_codes = [c.strip() for c in (permission_codes or []) if c and c.strip()]
    if cleaned_codes and actor is not None and not getattr(actor, "is_superuser", False):
        caller_codes = set(user_permission_codes(user=actor))
        unheld = set(cleaned_codes) - caller_codes
        if unheld:
            msg = f"Cannot create role with permissions caller does not hold: {', '.join(sorted(unheld))}."
            raise ValidationError({"permission_codes": msg})

    obj = Role(
        code=code.strip(),
        name=name.strip(),
        description=description or "",
        is_protected=is_protected,
    )
    obj.full_clean()
    obj.save()
    perms = _permissions_for_codes(permission_codes=cleaned_codes)
    if perms:
        obj.permissions.set(perms)

    record_security_audit_event(
        action=SecurityAuditEvent.Action.ROLE_CREATED,
        actor=actor,
        target_role=obj,
        role_code=obj.code,
        added_codes=cleaned_codes,
    )
    return obj


@transaction.atomic
def role_update(*, role_id: UUID, data: dict[str, Any], actor: User | None = None) -> Role:
    obj = role_get(role_id=role_id)
    if obj.is_protected and actor is not None and not getattr(actor, "is_superuser", False):
        raise ValidationError({"role_id": "Only a superuser can modify protected roles."})

    permission_codes = data.get("permission_codes")
    existing_codes = set(obj.permissions.values_list("code", flat=True))
    added_codes: list[str] = []
    removed_codes: list[str] = []

    if permission_codes is not None:
        cleaned_codes = [c.strip() for c in permission_codes if c and c.strip()]
        new_codes_set = set(cleaned_codes)
        newly_added = new_codes_set - existing_codes
        if newly_added and actor is not None and not getattr(actor, "is_superuser", False):
            caller_codes = set(user_permission_codes(user=actor))
            unheld = newly_added - caller_codes
            if unheld:
                raise ValidationError({
                    "permission_codes": f"Cannot grant permissions caller does not hold: {', '.join(sorted(unheld))}.",
                })
        added_codes = sorted(newly_added)
        removed_codes = sorted(existing_codes - new_codes_set)

    for field, value in data.items():
        if field in _ROLE_UPDATE_FIELDS:
            setattr(obj, field, value)
    obj.full_clean()
    obj.save()
    if permission_codes is not None:
        obj.permissions.set(_permissions_for_codes(permission_codes=permission_codes))

    record_security_audit_event(
        action=SecurityAuditEvent.Action.ROLE_UPDATED,
        actor=actor,
        target_role=obj,
        role_code=obj.code,
        added_codes=added_codes,
        removed_codes=removed_codes,
    )
    return obj


def role_delete(*, role_id: UUID, requesting_user: User) -> Role:
    obj = role_get(role_id=role_id)
    if obj.is_protected and not getattr(requesting_user, "is_superuser", False):
        raise ValidationError({"role_id": "Only a superuser can delete protected roles."})
    obj.delete(user=requesting_user)
    record_security_audit_event(
        action=SecurityAuditEvent.Action.ROLE_DELETED,
        actor=requesting_user,
        target_role=obj,
        role_code=obj.code,
    )
    return obj
