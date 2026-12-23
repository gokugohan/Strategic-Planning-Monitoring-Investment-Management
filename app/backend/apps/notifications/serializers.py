from rest_framework import serializers

from .models import Notification
from .texts import LANGUAGES, TEMPLATES, render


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

    def to_representation(self, obj):
        """Show the text in ``?lang=``, else in the reader's own language."""
        data = super().to_representation(obj)
        request = self.context.get("request")
        if request is not None and obj.template in TEMPLATES:
            language = request.query_params.get("lang")
            if language not in LANGUAGES:
                language = request.user.language
            data["title"], data["message"] = render(obj.template, obj.values, language)
        return data

    def get_entity_type(self, obj) -> str | None:
        if obj.content_type_id:
            return f"{obj.content_type.app_label}.{obj.content_type.model}"
        return None
