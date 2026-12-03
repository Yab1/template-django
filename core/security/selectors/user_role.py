from uuid import UUID

from django.db.models import QuerySet
from django.shortcuts import get_object_or_404

from core.security.models import UserRole
from core.users.models import User


def user_role_list(*, user_id: UUID) -> QuerySet[UserRole]:
    get_object_or_404(User, pk=user_id)
    return (
        UserRole.objects.filter(user_id=user_id, role__deleted_at__isnull=True)
        .select_related("role")
        .prefetch_related("role__permissions")
        .order_by("role__code")
    )


def users_with_permission(*, action: str) -> QuerySet[User]:
    """Active users who hold ``action`` through a role, plus superusers, who hold every action."""
    from django.db.models import Q

    from core.security.aliases import aliases_for

    codes = [action, *aliases_for(action=action)]
    return (
        User.objects.filter(is_active=True)
        .filter(
            Q(is_superuser=True)
            | Q(
                security_role_links__role__deleted_at__isnull=True,
                security_role_links__role__permissions__code__in=codes,
            ),
        )
        .distinct()
    )
