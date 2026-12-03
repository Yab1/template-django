"""Read-only querysets for users app."""

from django.db.models import QuerySet

from core.users.authz import authorize_queryset
from core.users.filters import UserFilter
from core.users.models import User

_RESOURCE_USER = "User"


def user_list(
    *,
    filters: dict | None = None,
    requesting_user: User,
) -> QuerySet[User]:
    """Paginated user directory for staff accounts."""
    filters = dict(filters or {})
    filters.pop("limit", None)
    filters.pop("offset", None)

    base = User.objects.order_by("email")
    qs = authorize_queryset(
        queryset=base,
        user=requesting_user,
        action="users:user:list",
        resource_code=_RESOURCE_USER,
    )
    return UserFilter(filters, qs).qs
