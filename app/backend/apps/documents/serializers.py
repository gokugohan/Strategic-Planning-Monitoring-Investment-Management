from django.contrib.contenttypes.models import ContentType
from rest_framework import serializers

from .models import Document, DocumentVersion


class DocumentVersionSerializer(serializers.ModelSerializer):
    uploaded_by_email = serializers.CharField(
        source="uploaded_by.email", default=None, read_only=True
    )

    class Meta:
        model = DocumentVersion
        fields = [
            "id",
            "version",
            "original_filename",
            "content_type",
            "size",
            "uploaded_by",
            "uploaded_by_email",
            "created_at",
        ]


class DocumentSerializer(serializers.ModelSerializer):
    ministry_name = serializers.CharField(source="ministry.name", read_only=True)
    category_display = serializers.CharField(source="get_category_display", read_only=True)
    entity_type = serializers.SerializerMethodField()
    latest_version = serializers.SerializerMethodField()
    latest_filename = serializers.SerializerMethodField()
    version_count = serializers.IntegerField(source="versions.count", read_only=True)
    download_url = serializers.SerializerMethodField()

    class Meta:
        model = Document
        fields = [
            "id",
            "title",
            "description",
            "category",
            "category_display",
            "ministry",
            "ministry_name",
            "entity_type",
            "object_id",
            "latest_version",
            "latest_filename",
            "version_count",
            "download_url",
            "uploaded_by",
            "created_at",
        ]

    def get_entity_type(self, obj):
        if obj.content_type_id:
            return f"{obj.content_type.app_label}.{obj.content_type.model}"
        return None

    def get_latest_version(self, obj):
        latest = obj.latest_version
        return latest.version if latest else None

    def get_latest_filename(self, obj):
        latest = obj.latest_version
        return latest.original_filename if latest else None

    def get_download_url(self, obj):
        request = self.context.get("request")
        path = f"/api/documents/{obj.id}/download/"
        return request.build_absolute_uri(path) if request else path


class DocumentCreateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=512)
    description = serializers.CharField(required=False, allow_blank=True, default="")
    category = serializers.ChoiceField(
        choices=Document._meta.get_field("category").choices, default="other"
    )
    ministry = serializers.PrimaryKeyRelatedField(
        queryset=Document._meta.get_field("ministry").related_model.objects.all()
    )
    entity_type = serializers.CharField(required=False, allow_blank=True, default="")
    entity_id = serializers.IntegerField(required=False, allow_null=True, default=None)
    file = serializers.FileField()

    def validate(self, attrs):
        entity_type = attrs.get("entity_type") or ""
        entity_id = attrs.get("entity_id")
        if bool(entity_type) != bool(entity_id):
            raise serializers.ValidationError("Provide both entity_type and entity_id, or neither.")
        if entity_type:
            try:
                app_label, model = entity_type.split(".")
                attrs["_content_type"] = ContentType.objects.get(app_label=app_label, model=model)
            except (ValueError, ContentType.DoesNotExist) as exc:
                raise serializers.ValidationError(
                    {"entity_type": "Use 'app_label.model' for an existing model."}
                ) from exc
        return attrs

    def create(self, validated):
        user = self.context["request"].user
        upload = validated["file"]
        ct = validated.get("_content_type")
        document = Document.objects.create(
            title=validated["title"],
            description=validated["description"],
            category=validated["category"],
            ministry=validated["ministry"],
            content_type=ct,
            object_id=validated.get("entity_id"),
            uploaded_by=user,
        )
        DocumentVersion.objects.create(
            document=document,
            version=1,
            file=upload,
            original_filename=upload.name,
            content_type=getattr(upload, "content_type", "") or "",
            size=upload.size,
            uploaded_by=user,
        )
        return document


class DocumentVersionUploadSerializer(serializers.Serializer):
    file = serializers.FileField()
