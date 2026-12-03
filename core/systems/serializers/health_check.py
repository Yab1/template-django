from drf_spectacular.utils import extend_schema_serializer
from rest_framework import serializers


class _ReadyChecksSerializer(serializers.Serializer):
    database = serializers.ChoiceField(choices=["ok", "error"])
    schema = serializers.ChoiceField(choices=["ok", "outdated", "error"])
    cache = serializers.ChoiceField(choices=["ok", "error", "not_configured"])


class _HealthChecksSerializer(_ReadyChecksSerializer):
    celery_broker = serializers.ChoiceField(choices=["ok", "error", "not_configured"])
    minio = serializers.ChoiceField(choices=["ok", "error", "not_configured"])


class _HealthFlagsSerializer(serializers.Serializer):
    debug = serializers.BooleanField()
    environment = serializers.CharField()
    app_name = serializers.CharField()
    auth_required = serializers.BooleanField()
    permissions = serializers.BooleanField()
    rate_limit = serializers.BooleanField()
    swagger = serializers.BooleanField()
    seed = serializers.BooleanField()
    files = serializers.BooleanField()
    mail = serializers.BooleanField()
    cache_enabled = serializers.BooleanField()
    storage_driver = serializers.CharField()
    cache_backend = serializers.CharField()
    celery_eager = serializers.BooleanField()
    celery_broker_configured = serializers.BooleanField()
    minio_storage = serializers.BooleanField()
    cors = serializers.BooleanField()
    sentry = serializers.BooleanField()
    email_backend = serializers.CharField()
    channels_backend = serializers.CharField()


@extend_schema_serializer(component_name="SystemLiveOutput")
class SystemLiveOutputSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=["ok"])
    version = serializers.CharField()


@extend_schema_serializer(component_name="SystemReadyOutput")
class SystemReadyOutputSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=["ok", "unhealthy"])
    version = serializers.CharField()
    checks = _ReadyChecksSerializer()


@extend_schema_serializer(component_name="SystemHealthOutput")
class SystemHealthOutputSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=["ok", "unhealthy"])
    version = serializers.CharField()
    env = serializers.CharField()
    checks = _HealthChecksSerializer()
    flags = _HealthFlagsSerializer()


# Back-compat name used by older OpenAPI snapshots / imports.
SystemHealthCheckOutputSerializer = SystemHealthOutputSerializer
