from django.urls import path

from core.users.apis import (
    UserListApi,
    UserPasswordResetApi,
    UserUpdateApi,
)

app_name = "users"

urlpatterns = [
    path("users/", UserListApi.as_view(), name="user-list"),
    path("users/<uuid:id>/password/", UserPasswordResetApi.as_view(), name="user-password-reset"),
    path("users/<uuid:id>/update/", UserUpdateApi.as_view(), name="user-update"),
]
