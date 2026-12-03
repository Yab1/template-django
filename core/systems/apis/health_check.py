from dataclasses import asdict

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from core.api.renderers import DEFAULT_META
from core.api.serializers import build_error_response_serializer, build_success_response_serializer
from core.systems.constants import OPENAPI_TAG_SYSTEMS
from core.systems.selectors import system_health_get, system_live_get, system_ready_get
from core.systems.serializers import (
    SystemHealthOutputSerializer,
    SystemLiveOutputSerializer,
    SystemReadyOutputSerializer,
)


def _ok(serializer_class, payload) -> Response:
    return Response(data=serializer_class(asdict(payload)).data, status=status.HTTP_200_OK)


def _unavailable(serializer_class, payload, *, message: str) -> Response:
    inner = serializer_class(asdict(payload)).data
    return Response(
        data={
            "status": "error",
            "result": inner,
            "meta": DEFAULT_META,
            "message": message,
        },
        status=status.HTTP_503_SERVICE_UNAVAILABLE,
    )


class SystemLiveApi(APIView):
    """Process liveness. No dependency probes."""

    permission_classes = [AllowAny]
    authentication_classes: list = []

    OutputSerializer = SystemLiveOutputSerializer
    SuccessResponseSerializer = build_success_response_serializer(
        component_name="SystemLiveSuccessResponse",
        result_serializer=OutputSerializer,
    )

    @extend_schema(
        operation_id="systems_live",
        tags=[OPENAPI_TAG_SYSTEMS],
        request=None,
        responses={200: SuccessResponseSerializer},
        description=(
            "Process is up. Does not check Postgres, Redis, Celery, or MinIO. "
            "Always 200 when this worker can serve HTTP."
        ),
        summary="Liveness",
    )
    def get(self, request) -> Response:
        return _ok(self.OutputSerializer, system_live_get())


class SystemReadyApi(APIView):
    """Traffic readiness. Deploy / load-balancer healthcheck."""

    permission_classes = [AllowAny]
    authentication_classes: list = []

    OutputSerializer = SystemReadyOutputSerializer
    SuccessResponseSerializer = build_success_response_serializer(
        component_name="SystemReadySuccessResponse",
        result_serializer=OutputSerializer,
    )
    ErrorResponseSerializer = build_error_response_serializer(
        component_name="SystemReadyErrorResponse",
        result_serializer=OutputSerializer,
    )

    @extend_schema(
        operation_id="systems_ready",
        tags=[OPENAPI_TAG_SYSTEMS],
        request=None,
        responses={200: SuccessResponseSerializer, 503: ErrorResponseSerializer},
        description=(
            "Database ping, applied migrations, and cache (skipped as ``not_configured`` when DummyCache). "
            "Does not probe Celery broker or MinIO. 503 when any required check is ``error`` or schema is "
            "``outdated``. Deploy scripts wait on this path."
        ),
        summary="Readiness",
    )
    def get(self, request) -> Response:
        result = system_ready_get()
        if result.status == "ok":
            return _ok(self.OutputSerializer, result)
        return _unavailable(
            self.OutputSerializer,
            result,
            message="One or more required dependencies are unhealthy.",
        )


class SystemHealthApi(APIView):
    """Diagnostic health: ready probes plus extra components and flags."""

    permission_classes = [AllowAny]
    authentication_classes: list = []

    OutputSerializer = SystemHealthOutputSerializer
    SuccessResponseSerializer = build_success_response_serializer(
        component_name="SystemHealthSuccessResponse",
        result_serializer=OutputSerializer,
    )
    ErrorResponseSerializer = build_error_response_serializer(
        component_name="SystemHealthErrorResponse",
        result_serializer=OutputSerializer,
    )

    @extend_schema(
        operation_id="systems_health",
        tags=[OPENAPI_TAG_SYSTEMS],
        request=None,
        responses={200: SuccessResponseSerializer, 503: ErrorResponseSerializer},
        description=(
            "Same required checks as ``/ready/``, plus Celery broker, MinIO (when default storage), "
            "and a flags dump. Extra component ``error`` values are reported only and do not change HTTP "
            "status. 503 only when the ready-set is unhealthy."
        ),
        summary="Diagnostic health",
    )
    def get(self, request) -> Response:
        result = system_health_get()
        if result.status == "ok":
            return _ok(self.OutputSerializer, result)
        return _unavailable(
            self.OutputSerializer,
            result,
            message="One or more required dependencies are unhealthy.",
        )


# Older name used by config.urls before the live/ready split.
SystemHealthCheckApi = SystemHealthApi
