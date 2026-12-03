"""Optional catalog aliases: holding one code can satisfy another action."""

from __future__ import annotations

_ALIASES: dict[str, tuple[str, ...]] = {}


def register_permission_aliases(*, action: str, granted_by: tuple[str, ...]) -> None:
    cleaned = action.strip()
    if not cleaned:
        raise ValueError("Permission action is required.")
    codes = tuple(code.strip() for code in granted_by if code and code.strip())
    existing = _ALIASES.get(cleaned)
    if existing is not None and existing != codes:
        raise ValueError(f"Aliases for {cleaned!r} are already registered.")
    _ALIASES[cleaned] = codes


def aliases_for(*, action: str) -> tuple[str, ...]:
    return _ALIASES.get(action.strip(), ())
