from rest_framework import serializers

from .models import AuditLog


class AuditLogSerializer(serializers.ModelSerializer):
    actor_name = serializers.SerializerMethodField()
    action_display = serializers.CharField(source='get_action_display', read_only=True)

    class Meta:
        model = AuditLog
        fields = [
            'id', 'actor', 'actor_name', 'actor_email', 'action', 'action_display',
            'entity', 'entity_id', 'changes', 'reason',
            'ip_address', 'user_agent', 'created_at',
        ]
        read_only_fields = fields

    def get_actor_name(self, obj) -> str | None:
        return actor_name(obj.actor)


def actor_name(user):
    if user is None:
        return None
    return user.full_name or user.email


class HistoryEntrySerializer(serializers.ModelSerializer):
    """One entry of a record's change history, as shown to ordinary users:
    who, when, what changed and why (no IP address or user agent)."""

    actor_name = serializers.SerializerMethodField()

    class Meta:
        model = AuditLog
        fields = ['id', 'action', 'actor_name', 'changes', 'reason', 'created_at']
        read_only_fields = fields

    def get_actor_name(self, obj) -> str | None:
        return actor_name(obj.actor)
