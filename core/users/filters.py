from __future__ import annotations

from typing import Any

import django_filters
from django.db.models import Q, QuerySet

from core.common.filters import CreatedUpdatedFilterSetMixin
from core.users.models import User


class UserFilter(CreatedUpdatedFilterSetMixin, django_filters.FilterSet):
    is_visible = django_filters.BooleanFilter(field_name="is_visible", lookup_expr="exact")
    is_deleted = django_filters.BooleanFilter(field_name="deleted_at", lookup_expr="isnull", exclude=True)
    is_active = django_filters.BooleanFilter(field_name="is_active", lookup_expr="exact")
    email = django_filters.CharFilter(field_name="email", lookup_expr="icontains")
    role_id = django_filters.UUIDFilter(method="filter_role_id")
    branch_id = django_filters.UUIDFilter(method="filter_branch_id")
    last_active_from = django_filters.IsoDateTimeFilter(field_name="last_login", lookup_expr="gte")
    last_active_to = django_filters.IsoDateTimeFilter(field_name="last_login", lookup_expr="lte")
    search = django_filters.CharFilter(method="filter_search")
    order_by = django_filters.OrderingFilter(
        fields=[
            ("created_at", "created_at"),
            ("updated_at", "updated_at"),
            ("deleted_at", "deleted_at"),
            ("email", "email"),
            ("first_name", "first_name"),
            ("last_name", "last_name"),
            ("last_login", "last_login"),
        ],
    )
    ordering = django_filters.OrderingFilter(
        fields=[
            ("created_at", "created_at"),
            ("updated_at", "updated_at"),
            ("deleted_at", "deleted_at"),
            ("email", "email"),
            ("first_name", "first_name"),
            ("last_name", "last_name"),
            ("last_login", "last_login"),
        ],
    )

    class Meta:
        model = User
        fields = []

    def filter_role_id(self, queryset: QuerySet, name: str, value: Any) -> QuerySet:
        if not value:
            return queryset
        return queryset.filter(Q(user_roles__role_id=value) | Q(roles__id=value)).distinct()

    def filter_branch_id(self, queryset: QuerySet, name: str, value: Any) -> QuerySet:
        if not value:
            return queryset
        return queryset.filter(user_branches__branch_id=value).distinct()

    def filter_search(self, queryset: QuerySet, name: str, value: Any) -> QuerySet:
        if not value or not str(value).strip():
            return queryset
        q = str(value).strip()
        return queryset.filter(
            Q(email__icontains=q) | Q(first_name__icontains=q) | Q(last_name__icontains=q) | Q(username__icontains=q),
        ).distinct()
