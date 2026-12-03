"""
Shared reusable filter classes and mixins for django-filter across core apps.
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

import django_filters
from django.db.models import QuerySet


class MultiValueCharFilter(django_filters.BaseInFilter, django_filters.CharFilter):
    """
    Accepts comma-separated values (e.g. status=open,under_review)
    or repeated parameters (e.g. status=open&status=under_review).
    """

    def filter(self, qs: QuerySet, value: Any) -> QuerySet:
        if not value:
            return qs
        # Normalize and filter out empty strings
        if isinstance(value, (list, tuple, set)):
            cleaned = [str(v).strip() for v in value if str(v).strip()]
        elif isinstance(value, str):
            cleaned = [v.strip() for v in value.split(",") if v.strip()]
        else:
            cleaned = [value]
        if not cleaned:
            return qs
        return super().filter(qs, cleaned)


class MultiValueUUIDFilter(django_filters.BaseInFilter, django_filters.UUIDFilter):
    """
    Accepts comma-separated UUID strings or repeated UUID parameters.
    """

    def filter(self, qs: QuerySet, value: Any) -> QuerySet:
        if not value:
            return qs
        if isinstance(value, (list, tuple, set)):
            raw_items = [str(v).strip() for v in value if str(v).strip()]
        elif isinstance(value, str):
            raw_items = [v.strip() for v in value.split(",") if v.strip()]
        else:
            raw_items = [str(value).strip()]

        cleaned: list[UUID] = []
        for item in raw_items:
            try:
                cleaned.append(UUID(item) if not isinstance(item, UUID) else item)
            except (ValueError, TypeError):
                continue

        if not cleaned:
            return qs.none() if raw_items else qs
        return super().filter(qs, cleaned)


class CreatedUpdatedFilterSetMixin(django_filters.FilterSet):
    """
    Standard date range filters for models inheriting from BaseModel.
    """

    created_from = django_filters.IsoDateTimeFilter(field_name="created_at", lookup_expr="gte")
    created_to = django_filters.IsoDateTimeFilter(field_name="created_at", lookup_expr="lte")
    updated_from = django_filters.IsoDateTimeFilter(field_name="updated_at", lookup_expr="gte")
    updated_to = django_filters.IsoDateTimeFilter(field_name="updated_at", lookup_expr="lte")
