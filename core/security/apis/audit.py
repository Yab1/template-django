from typing import Any, cast

from drf_spectacular.utils import extend_schema
from rest_framework.response import Response

from core.api.pagination import LimitOffsetPagination, get_paginated_response
from core.api.serializers import build_paginated_result_serializer, build_success_response_serializer
from core.api.views import AuthorizedAPIView
from core.security.constants import OPENAPI_TAG_SECURITY
from core.security.selectors.audit import security_audit_event_list
from core.security.serializers.audit import (
    SecurityAuditEventListQuerySerializer,
    SecurityAuditEventOutputSerializer,
)


class SecurityAuditEventListApi(AuthorizedAPIView):
    """Append-only audit trail of role assignments, revocations, and permission changes."""

    authorization_resource_code = "SecurityAuditEvent"
    authorization_action = "security:audit_event:list"

    class Pagination(LimitOffsetPagination):
        default_limit = 50
        max_limit = 200

    QuerySerializer = SecurityAuditEventListQuerySerializer
    PaginatedResultSerializer = build_paginated_result_serializer(
        component_name="SecurityAuditEventListPaginatedResult",
        item_serializer=SecurityAuditEventOutputSerializer,
    )
    SuccessResponseSerializer = build_success_response_serializer(
        component_name="SecurityAuditEventListSuccessResponse",
        result_serializer=PaginatedResultSerializer,
    )

    @extend_schema(
        operation_id="security_audit_event_list",
        tags=[OPENAPI_TAG_SECURITY],
        parameters=[QuerySerializer],
        responses={200: SuccessResponseSerializer},
        summary="List security audit events",
    )
    def get(self, request) -> Response:
        serializer = self.QuerySerializer(data=request.query_params.dict())
        serializer.is_valid(raise_exception=True)
        queryset = security_audit_event_list(filters=cast(dict[str, Any], serializer.validated_data))
        return get_paginated_response(
            pagination_class=self.Pagination,
            serializer_class=SecurityAuditEventOutputSerializer,
            queryset=queryset,
            request=request,
            view=self,
        )
