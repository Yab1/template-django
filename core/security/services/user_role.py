from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404

from core.security.models import Role, SecurityAuditEvent, UserRole
from core.security.selectors.role import role_get
from core.security.services.audit import record_security_audit_event
from core.security.services.check import clear_user_permission_cache, user_permission_codes
from core.users.models import User


@transaction.atomic
def user_role_assign(*, user: User, role: Role, assigned_by: User | None = None) -> UserRole:
    if role.deleted_at is not None:
        raise ValidationError({"role_id": "Cannot assign a deleted role."})

    # Protected role guard
    if (role.is_protected or role.code == "platform_full") and assigned_by is not None:
        if not getattr(assigned_by, "is_superuser", False):
            raise ValidationError({"role_id": "Only a superuser can assign protected administrative roles."})

    # Escalation guard: caller cannot assign codes they do not hold
    if assigned_by is not None and not getattr(assigned_by, "is_superuser", False):
        caller_codes = set(user_permission_codes(user=assigned_by))
        role_codes = set(role.permissions.values_list("code", flat=True))
        unheld = role_codes - caller_codes
        if unheld:
            raise ValidationError({
                "role_id": f"Cannot assign role with permissions caller does not hold: {', '.join(sorted(unheld))}.",
            })

    link, created = UserRole.objects.get_or_create(
        user=user,
        role=role,
        defaults={"assigned_by": assigned_by},
    )
    clear_user_permission_cache(user=user)

    if created:
        record_security_audit_event(
            action=SecurityAuditEvent.Action.USER_ROLE_ASSIGNED,
            actor=assigned_by,
            target_user=user,
            target_role=role,
            role_code=role.code,
        )
    return link


def user_role_assign_by_ids(
    *,
    user_id: UUID,
    role_id: UUID,
    assigned_by: User | None = None,
) -> UserRole:
    user = get_object_or_404(User, pk=user_id)
    role = role_get(role_id=role_id)
    return user_role_assign(user=user, role=role, assigned_by=assigned_by)


def user_role_revoke(*, user_id: UUID, role_id: UUID, actor: User | None = None) -> None:
    user = get_object_or_404(User, pk=user_id)
    role = role_get(role_id=role_id)

    if (role.is_protected or role.code == "platform_full") and actor is not None:
        if not getattr(actor, "is_superuser", False):
            raise ValidationError({"role_id": "Only a superuser can revoke protected administrative roles."})

    deleted, _ = UserRole.objects.filter(user_id=user_id, role_id=role_id).delete()
    if not deleted:
        raise ValidationError({"role_id": "Role is not assigned to this user."})
    clear_user_permission_cache(user=user)

    record_security_audit_event(
        action=SecurityAuditEvent.Action.USER_ROLE_REVOKED,
        actor=actor,
        target_user=user,
        target_role=role,
        role_code=role.code,
    )
