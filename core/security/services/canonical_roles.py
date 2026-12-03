from __future__ import annotations

from core.security.models import Role
from core.security.registry import all_permission_specs
from core.security.services.permission import ensure_permissions_synced
from core.security.services.role import role_create, role_update


def _all_registered_codes() -> list[str]:
    return sorted(spec.code for spec in all_permission_specs())


def _read_only_codes() -> list[str]:
    """All get and list codes across registered permissions."""
    return sorted(
        spec.code
        for spec in all_permission_specs()
        if spec.code.endswith(":list")
        or spec.code.endswith(":list_all")
        or spec.code.endswith(":get")
        or ":read" in spec.code
    )


def security_admin_permission_codes() -> list[str]:
    return sorted(spec.code for spec in all_permission_specs() if spec.code.startswith("security:"))


CANONICAL_ROLES = [
    {
        "code": "auditor",
        "name": "Auditor",
        "description": "Read-only access to registered list and get permissions.",
        "codes_fn": _read_only_codes,
        "is_protected": False,
    },
    {
        "code": "security_admin",
        "name": "Security Administrator",
        "description": "Role and user assignment administration (protected role).",
        "codes_fn": security_admin_permission_codes,
        "is_protected": True,
    },
    {
        "code": "platform_full",
        "name": "Platform Super Administrator",
        "description": "Full administrative access across registered permissions (protected role).",
        "codes_fn": _all_registered_codes,
        "is_protected": True,
    },
]


def ensure_canonical_roles() -> dict[str, Role]:
    """Idempotently seed or sync all canonical roles in the system."""
    ensure_permissions_synced()
    results: dict[str, Role] = {}

    for spec in CANONICAL_ROLES:
        code = spec["code"]
        name = spec["name"]
        description = spec["description"]
        is_protected = spec.get("is_protected", False)
        codes = spec["codes_fn"]()

        role = Role.objects.filter(code=code).first()
        if role is None:
            role = role_create(
                code=code,
                name=name,
                description=description,
                permission_codes=codes,
                is_protected=is_protected,
            )
        else:
            if role.deleted_at is not None:
                role.restore()
            if role.is_protected != is_protected:
                role.is_protected = is_protected
                role.save(update_fields=["is_protected"])
            existing_codes = set(role.permissions.values_list("code", flat=True))
            if existing_codes != set(codes):
                role_update(role_id=role.id, data={"permission_codes": codes})
                role.refresh_from_db()
        results[code] = role

    return results
