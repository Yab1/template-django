from typing import TypeVar

from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.db.models import QuerySet
from django.utils.translation import gettext_lazy as _

from core.security.aliases import aliases_for
from core.security.models import Permission
from core.security.services.permission import ensure_permissions_synced
from core.users.models import User

_ModelT = TypeVar("_ModelT", bound=QuerySet)

_CACHE_ATTR = "_security_permission_codes"


def user_permission_codes(*, user: User) -> frozenset[str]:
    ensure_permissions_synced()
    cached = getattr(user, _CACHE_ATTR, None)
    if cached is not None:
        return cached
    codes = set(
        Permission.objects.filter(
            roles__deleted_at__isnull=True,
            roles__user_links__user=user,
        )
        .values_list("code", flat=True)
        .distinct(),
    )
    try:
        user_roles = set(
            user.security_role_links.filter(role__deleted_at__isnull=True).values_list("role__code", flat=True),
        )
        if user_roles:
            from core.security.services.canonical_roles import CANONICAL_ROLES

            for spec in CANONICAL_ROLES:
                if spec.get("code") in user_roles:
                    fn = spec.get("codes_fn")
                    if callable(fn):
                        codes.update(fn())
    except Exception:
        pass

    res = frozenset(codes)
    setattr(user, _CACHE_ATTR, res)
    return res


def clear_user_permission_cache(*, user: User) -> None:
    if hasattr(user, _CACHE_ATTR):
        delattr(user, _CACHE_ATTR)


def user_has_permission(*, user: User, action: str) -> bool:
    if user is None or not getattr(user, "is_authenticated", False):
        return False
    if not getattr(user, "is_active", True):
        return False
    if not getattr(settings, "PERMISSIONS_ENABLED", True):
        return True
    if getattr(user, "is_superuser", False):
        return True
    if not action:
        return False
    codes = user_permission_codes(user=user)
    if action in codes:
        return True
    return any(alias in codes for alias in aliases_for(action=action))


def authorize(
    *,
    user: User,
    action: str,
    resource_code: str | None = None,
    resource_identifier: str | None = None,
) -> None:
    del resource_code, resource_identifier
    if user_has_permission(user=user, action=action):
        return
    raise PermissionDenied(_("You do not have permission to perform this action."))


def authorize_queryset(
    *,
    queryset: _ModelT,
    user: User,
    action: str,
    resource_code: str | None = None,
) -> _ModelT:
    del resource_code
    if user_has_permission(user=user, action=action):
        return queryset
    return queryset.none()
