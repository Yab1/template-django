from typing import Any, cast

from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.signals import user_logged_in
from django.core.exceptions import ValidationError as DjangoValidationError
from drf_spectacular.utils import extend_schema_serializer
from rest_framework import serializers as _s
from rest_framework_simplejwt.serializers import TokenBlacklistSerializer, TokenObtainPairSerializer

from core.users.constants import PASSWORD_MAX_LENGTH
from core.users.serializers import UserCompactSerializer


def _role_codes_for(user: Any) -> list[str]:
    links = getattr(user, "security_role_links", None)
    if links is None:
        return []
    return list(links.filter(role__deleted_at__isnull=True).values_list("role__code", flat=True))


def _roles_payload(user: Any) -> list[str]:
    roles = _role_codes_for(user)
    if getattr(user, "is_superuser", False) and "admin" not in roles:
        roles.insert(0, "admin")
    elif getattr(user, "is_admin", False) and "admin" not in roles:
        roles.insert(0, "admin")
    return roles


@extend_schema_serializer(component_name="MeUserOutput")
class MeUserOutputSerializer(UserCompactSerializer):
    phone_number = _s.IntegerField()
    is_active = _s.BooleanField()
    is_staff = _s.BooleanField()
    is_admin = _s.BooleanField()
    is_superuser = _s.BooleanField()
    roles = _s.SerializerMethodField()
    role = _s.SerializerMethodField()
    must_change_password = _s.BooleanField(
        help_text=(
            "True when the account was provisioned with a temporary password. "
            "Redirect to the set-password page when this is true."
        ),
    )

    def get_roles(self, obj) -> list[str]:
        return _roles_payload(obj)

    def get_role(self, obj) -> str | None:
        roles = self.get_roles(obj)
        return roles[0] if roles else None


@extend_schema_serializer(component_name="MeOutput")
class MeOutputSerializer(_s.Serializer):
    user = MeUserOutputSerializer()


@extend_schema_serializer(component_name="CurrentUserPasswordChangeInput")
class CurrentUserPasswordChangeInputSerializer(_s.Serializer):
    current_password = _s.CharField(
        write_only=True,
        required=True,
        allow_blank=False,
        max_length=PASSWORD_MAX_LENGTH,
    )
    new_password = _s.CharField(
        write_only=True,
        min_length=1,
        max_length=PASSWORD_MAX_LENGTH,
    )

    def validate_new_password(self, value: str) -> str:
        user = self.context["request"].user
        try:
            validate_password(value, user)
        except DjangoValidationError as exc:
            if hasattr(exc, "error_dict"):
                raise _s.ValidationError(detail=dict(exc.message_dict)) from exc
            raise _s.ValidationError(detail=list(exc.messages)) from exc
        return value


@extend_schema_serializer(component_name="CurrentUserPasswordChangeOutput")
class CurrentUserPasswordChangeOutputSerializer(_s.Serializer):
    updated = _s.BooleanField()


@extend_schema_serializer(component_name="PasswordResetConfirmInput")
class PasswordResetConfirmInputSerializer(_s.Serializer):
    uid = _s.CharField(
        required=True,
        write_only=True,
        help_text="URL-safe base64-encoded user primary key (from reset link).",
    )
    token = _s.CharField(
        required=True,
        write_only=True,
        help_text="One-time reset token (from reset link). Invalidated once used.",
    )
    new_password = _s.CharField(
        required=True,
        write_only=True,
        max_length=PASSWORD_MAX_LENGTH,
        help_text="New password. Must satisfy the configured Django password policy.",
    )

    def validate_new_password(self, value: str) -> str:
        try:
            validate_password(value)
        except DjangoValidationError as exc:
            if hasattr(exc, "error_dict"):
                raise _s.ValidationError(detail=dict(exc.message_dict)) from exc
            raise _s.ValidationError(detail=list(exc.messages)) from exc
        return value


@extend_schema_serializer(component_name="PasswordResetConfirmOutput")
class PasswordResetConfirmOutputSerializer(_s.Serializer):
    password_set = _s.BooleanField(
        help_text="True when the new password was accepted and must_change_password was cleared.",
    )


class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    """
    Same as SimpleJWT's pair serializer, but emits ``user_logged_in`` on success
    and adds ``id``, ``username``, ``email``, and ``roles`` to the response body
    (alongside ``refresh`` and ``access``).

    Session-based admin login already emits ``user_logged_in`` via ``django.contrib.auth.login()``.
    JWT obtain does not, so we send the signal explicitly for API logins.

    Credential field name follows ``User.USERNAME_FIELD`` (``username``).
    """

    @classmethod
    def get_token(cls, user: Any):
        token = super().get_token(user)
        token["username"] = getattr(user, "username", "")
        token["email"] = getattr(user, "email", "")
        token["is_superuser"] = bool(getattr(user, "is_superuser", False))
        token["is_staff"] = bool(getattr(user, "is_staff", False))
        token["is_admin"] = bool(getattr(user, "is_admin", False))

        roles = _roles_payload(user)
        token["roles"] = roles
        token["role"] = roles[0] if roles else None
        return token

    def __init__(self, *args: Any, **kwargs: Any):
        super().__init__(*args, **kwargs)
        self.fields[self.username_field].required = False
        self.fields["email"] = _s.CharField(write_only=True, required=False)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        # Resolve username if an email was supplied in username or email field
        username_val = attrs.get(self.username_field) or attrs.get("email")
        if not username_val:
            raise _s.ValidationError({self.username_field: ["This field is required."]})

        from core.users.models import User

        clean_val = str(username_val).strip()
        if not User.objects.filter(username=clean_val, deleted_at__isnull=True).exists():
            user_by_email = User.objects.filter(email__iexact=clean_val, deleted_at__isnull=True).first()
            if user_by_email:
                attrs[self.username_field] = user_by_email.get_username()
            else:
                attrs[self.username_field] = clean_val
        elif self.username_field not in attrs and "email" in attrs:
            attrs[self.username_field] = clean_val

        request = self.context.get("request")
        data = cast(dict[str, Any], super().validate(attrs))
        user = self.user
        if user is None:
            raise _s.ValidationError("Authentication failed: user not found")

        if request is not None:
            user_logged_in.send(sender=user.__class__, request=request, user=user)

        data["id"] = user.pk
        data["username"] = getattr(user, "username", "")
        data["email"] = getattr(user, "email", "")

        roles = _roles_payload(user)
        data["roles"] = roles
        data["role"] = roles[0] if roles else None
        data["is_superuser"] = bool(getattr(user, "is_superuser", False))
        data["is_staff"] = bool(getattr(user, "is_staff", False))
        data["is_admin"] = bool(getattr(user, "is_admin", False))
        return data


class CustomTokenBlacklistSerializer(TokenBlacklistSerializer):
    """Blacklist a refresh token (API logout)."""
