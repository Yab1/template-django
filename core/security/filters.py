from __future__ import annotations

from typing import Any

import django_filters
from django.db.models import QuerySet

from core.common.filters import CreatedUpdatedFilterSetMixin
from core.security.models import Permission, Role, UserRole


class PermissionFilter(CreatedUpdatedFilterSetMixin, django_filters.FilterSet):
    code = django_filters.CharFilter(field_name="code", lookup_expr="icontains")
    name = django_filters.CharFilter(field_name="name", lookup_expr="icontains")
    order_by = django_filters.OrderingFilter(
        fields=[
            ("code", "code"),
            ("name", "name"),
            ("created_at", "created_at"),
            ("updated_at", "updated_at"),
        ],
    )
    ordering = django_filters.OrderingFilter(
        fields=[
            ("code", "code"),
            ("name", "name"),
            ("created_at", "created_at"),
            ("updated_at", "updated_at"),
        ],
    )

    class Meta:
        model = Permission
        fields = []


class RoleFilter(CreatedUpdatedFilterSetMixin, django_filters.FilterSet):
    code = django_filters.CharFilter(field_name="code", lookup_expr="icontains")
    name = django_filters.CharFilter(field_name="name", lookup_expr="icontains")
    is_visible = django_filters.BooleanFilter(field_name="is_visible", lookup_expr="exact")
    is_system = django_filters.BooleanFilter(field_name="is_system", lookup_expr="exact")
    has_users = django_filters.BooleanFilter(method="filter_has_users")
    order_by = django_filters.OrderingFilter(
        fields=[
            ("code", "code"),
            ("name", "name"),
            ("created_at", "created_at"),
            ("updated_at", "updated_at"),
        ],
    )
    ordering = django_filters.OrderingFilter(
        fields=[
            ("code", "code"),
            ("name", "name"),
            ("created_at", "created_at"),
            ("updated_at", "updated_at"),
        ],
    )

    class Meta:
        model = Role
        fields = []

    def filter_has_users(self, queryset: QuerySet, name: str, value: Any) -> QuerySet:
        if value is None:
            return queryset
        active_roles_with_users = UserRole.objects.values_list("role_id", flat=True)
        if value:
            return queryset.filter(id__in=active_roles_with_users)
        return queryset.exclude(id__in=active_roles_with_users)
