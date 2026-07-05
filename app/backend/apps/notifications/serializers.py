from rest_framework import serializers

from .models import Notification


class NotificationSerializer(serializers.ModelSerializer):
    entity_type = serializers.SerializerMethodField()

    class Meta:
        model = Notification
        fields = [
            "id",
            "title",
            "message",
            "level",
            "category",
            "url",
            "is_read",
            "read_at",
            "entity_type",
            "object_id",
            "created_at",
        ]
        read_only_fields = fields

    def get_entity_type(self, obj):
        if obj.content_type_id:
            return f"{obj.content_type.app_label}.{obj.content_type.model}"
        return None
