from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend
from django.db.models import Q


class EmailOrUsernameModelBackend(ModelBackend):
    """
    Authenticate against User model using either username or email.
    Case-insensitive match on email or username, respecting soft deletion.
    """

    def authenticate(self, request, username=None, password=None, **kwargs):
        user_model = get_user_model()
        if username is None:
            username = kwargs.get(user_model.USERNAME_FIELD) or kwargs.get("email")
        if username is None or password is None:
            return None

        clean_identifier = str(username).strip()
        try:
            user = user_model.objects.filter(
                Q(username__iexact=clean_identifier) | Q(email__iexact=clean_identifier),
                deleted_at__isnull=True,
            ).first()
            if user and user.check_password(password) and self.user_can_authenticate(user):
                return user
        except Exception:
            return None
        return None
