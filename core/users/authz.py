"""Authorization helpers. Product checks go through ``core.security``."""

from django.core.exceptions import PermissionDenied
from django.utils.translation import gettext_lazy as _

from core.security.services import authorize, authorize_queryset, user_has_permission
from core.users.models import User

__all__ = [
    "authorize",
    "authorize_queryset",
    "authorize_self_or_staff",
    "user_has_permission",
]


def authorize_self_or_staff(*, user: User, target_user_id) -> None:
    """Self, or the users:user:update capability (not Django is_staff)."""
    if user.pk == target_user_id:
        return
    if user_has_permission(user=user, action="users:user:update"):
        return
    raise PermissionDenied(_("You do not have permission to perform this action."))
