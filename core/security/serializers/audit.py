from rest_framework import serializers

from core.security.models.audit import SecurityAuditEvent


class SecurityAuditEventListQuerySerializer(serializers.Serializer):
    action = serializers.CharField(required=False)
    role_code = serializers.CharField(required=False)
    actor_id = serializers.UUIDField(required=False)
    target_user_id = serializers.UUIDField(required=False)


class SecurityAuditEventOutputSerializer(serializers.ModelSerializer):
    actor_email = serializers.SerializerMethodField()
    target_user_email = serializers.SerializerMethodField()

    class Meta:
        model = SecurityAuditEvent
        fields = [
            "id",
            "action",
            "actor_id",
            "actor_email",
            "target_user_id",
            "target_user_email",
            "target_role_id",
            "role_code",
            "added_codes",
            "removed_codes",
            "ip_address",
            "request_id",
            "metadata",
            "created_at",
        ]

    def get_actor_email(self, obj: SecurityAuditEvent) -> str | None:
        return obj.actor.email if obj.actor else None

    def get_target_user_email(self, obj: SecurityAuditEvent) -> str | None:
        return obj.target_user.email if obj.target_user else None
