import pytest
from django.contrib.auth import authenticate, get_user_model
from rest_framework_simplejwt.exceptions import AuthenticationFailed

from core.authentication.serializers import CustomTokenObtainPairSerializer

User = get_user_model()


@pytest.mark.django_db
class TestEmailOrUsernameAuth:
    @pytest.fixture
    def user(self):
        return User.objects.create_user(
            username="ada.user",
            email="ada.user@example.com",
            phone_number=251911000000,
            password="+Template_password_2026",
            is_staff=True,
            is_superuser=True,
        )

    def test_authenticate_by_username(self, user):
        auth_user = authenticate(username="ada.user", password="+Template_password_2026")
        assert auth_user is not None
        assert auth_user.pk == user.pk

    def test_authenticate_by_email(self, user):
        auth_user = authenticate(username="ada.user@example.com", password="+Template_password_2026")
        assert auth_user is not None
        assert auth_user.pk == user.pk

    def test_authenticate_case_insensitive_email(self, user):
        auth_user = authenticate(username="ADA.USER@EXAMPLE.COM", password="+Template_password_2026")
        assert auth_user is not None
        assert auth_user.pk == user.pk

    def test_custom_token_obtain_with_email_in_username_field(self, user):
        serializer = CustomTokenObtainPairSerializer(
            data={"username": "ada.user@example.com", "password": "+Template_password_2026"},
        )
        assert serializer.is_valid(), serializer.errors
        data = serializer.validated_data
        assert "access" in data
        assert "refresh" in data
        assert data["email"] == "ada.user@example.com"
        assert data["username"] == "ada.user"
        assert data["is_superuser"] is True

    def test_custom_token_obtain_with_email_field(self, user):
        serializer = CustomTokenObtainPairSerializer(
            data={"email": "ada.user@example.com", "password": "+Template_password_2026"},
        )
        assert serializer.is_valid(), serializer.errors
        data = serializer.validated_data
        assert data["username"] == "ada.user"

    def test_custom_token_obtain_invalid_password(self, user):
        serializer = CustomTokenObtainPairSerializer(
            data={"username": "ada.user@example.com", "password": "WrongPassword123!"},
        )
        with pytest.raises(AuthenticationFailed):
            serializer.is_valid(raise_exception=True)
