from unittest.mock import MagicMock, patch
from uuid import uuid4

import pytest
from django.core.exceptions import ValidationError

from core.security.services.role import role_create, role_delete, role_update
from core.security.services.user_role import user_role_assign, user_role_revoke

# In unit tests without live postgres connection, bypass @transaction.atomic
_user_role_assign = getattr(user_role_assign, "__wrapped__", user_role_assign)
_user_role_revoke = getattr(user_role_revoke, "__wrapped__", user_role_revoke)
_role_create = getattr(role_create, "__wrapped__", role_create)
_role_update = getattr(role_update, "__wrapped__", role_update)
_role_delete = getattr(role_delete, "__wrapped__", role_delete)


@pytest.mark.unit
class TestProtectedRolesGuards:
    def test_non_superuser_cannot_assign_protected_role(self):
        user = MagicMock()
        actor = MagicMock(is_superuser=False)
        protected_role = MagicMock(is_protected=True, code="platform_full", deleted_at=None)

        with pytest.raises(ValidationError) as exc_info:
            _user_role_assign(user=user, role=protected_role, assigned_by=actor)
        assert "Only a superuser can assign protected administrative roles." in str(exc_info.value)

    def test_non_superuser_cannot_modify_protected_role(self):
        actor = MagicMock(is_superuser=False)
        protected_role = MagicMock(is_protected=True, code="platform_full")

        with patch("core.security.services.role.role_get", return_value=protected_role):
            with pytest.raises(ValidationError) as exc_info:
                _role_update(role_id=uuid4(), data={"name": "New Name"}, actor=actor)
            assert "Only a superuser can modify protected roles." in str(exc_info.value)

    def test_non_superuser_cannot_delete_protected_role(self):
        actor = MagicMock(is_superuser=False)
        protected_role = MagicMock(is_protected=True, code="platform_full")

        with patch("core.security.services.role.role_get", return_value=protected_role):
            with pytest.raises(ValidationError) as exc_info:
                _role_delete(role_id=uuid4(), requesting_user=actor)
            assert "Only a superuser can delete protected roles." in str(exc_info.value)


@pytest.mark.unit
class TestPrivilegeEscalationPrevention:
    def test_caller_cannot_assign_role_with_unheld_permissions(self):
        user = MagicMock()
        actor = MagicMock(is_superuser=False)
        role = MagicMock(is_protected=False, code="role_admin", deleted_at=None)
        role.permissions.values_list.return_value = ["users:user:approve", "users:user:list"]

        with patch(
            "core.security.services.user_role.user_permission_codes", return_value=frozenset(["users:user:list"])
        ):
            with pytest.raises(ValidationError) as exc_info:
                _user_role_assign(user=user, role=role, assigned_by=actor)
            assert "Cannot assign role with permissions caller does not hold: users:user:approve" in str(
                exc_info.value
            )

    def test_caller_cannot_add_unheld_permissions_to_role(self):
        actor = MagicMock(is_superuser=False)
        role = MagicMock(is_protected=False, code="role_reader")
        role.permissions.values_list.return_value = ["users:user:list"]

        with patch("core.security.services.role.role_get", return_value=role):
            with patch(
                "core.security.services.role.user_permission_codes", return_value=frozenset(["users:user:list"])
            ):
                with pytest.raises(ValidationError) as exc_info:
                    _role_update(
                        role_id=uuid4(),
                        data={"permission_codes": ["users:user:list", "users:user:approve"]},
                        actor=actor,
                    )
                assert "Cannot grant permissions caller does not hold: users:user:approve" in str(exc_info.value)

    def test_caller_cannot_create_role_with_unheld_permissions(self):
        actor = MagicMock(is_superuser=False)

        with patch("core.security.services.role.user_permission_codes", return_value=frozenset(["users:user:list"])):
            with pytest.raises(ValidationError) as exc_info:
                _role_create(
                    code="escalated_role",
                    name="Escalated",
                    permission_codes=["users:user:approve"],
                    actor=actor,
                )
            assert "Cannot create role with permissions caller does not hold: users:user:approve" in str(
                exc_info.value
            )


@pytest.mark.unit
class TestSecurityAuditEventLogging:
    def test_user_role_assign_records_audit_event(self):
        user = MagicMock()
        actor = MagicMock(is_superuser=True)
        role = MagicMock(is_protected=False, code="agent", deleted_at=None)
        mock_link = MagicMock()

        with patch("core.security.services.user_role.UserRole.objects.get_or_create", return_value=(mock_link, True)):
            with patch("core.security.services.user_role.record_security_audit_event") as mock_audit:
                _user_role_assign(user=user, role=role, assigned_by=actor)
                mock_audit.assert_called_once()
                kwargs = mock_audit.call_args.kwargs
                assert kwargs["action"] == "user_role_assigned"
                assert kwargs["actor"] == actor
                assert kwargs["role_code"] == "agent"

    def test_user_role_revoke_records_audit_event(self):
        user = MagicMock()
        actor = MagicMock(is_superuser=True)
        role = MagicMock(is_protected=False, code="agent")

        with patch("core.security.services.user_role.get_object_or_404", return_value=user):
            with patch("core.security.services.user_role.role_get", return_value=role):
                with patch("core.security.services.user_role.UserRole.objects.filter") as mock_filter:
                    mock_filter.return_value.delete.return_value = (1, {})
                    with patch("core.security.services.user_role.record_security_audit_event") as mock_audit:
                        _user_role_revoke(user_id=uuid4(), role_id=uuid4(), actor=actor)
                        mock_audit.assert_called_once()
                        kwargs = mock_audit.call_args.kwargs
                        assert kwargs["action"] == "user_role_revoked"
                        assert kwargs["actor"] == actor
                        assert kwargs["role_code"] == "agent"
