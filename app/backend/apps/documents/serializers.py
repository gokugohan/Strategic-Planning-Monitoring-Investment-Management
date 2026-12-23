from django.conf import settings
from django.contrib.contenttypes.models import ContentType
from django.db import transaction
from rest_framework import serializers

from apps.common.uploads import check_upload
from apps.planning.access import goals_visible_to
from apps.planning.models import StrategicGoal
from apps.rbac.permissions import scope_queryset_to_user

from .models import Document, DocumentVersion

# Records a document can be attached to.
LINKABLE = {
    "planning.strategicgoal",
    "planning.program",
    "indicators.indicator",
    "proposals.projectproposal",
    "budget.budgetallocation",
}


def validate_upload(upload):
    return check_upload(
        upload, settings.DOCUMENT_ALLOWED_EXTENSIONS, settings.DOCUMENT_MAX_UPLOAD_MB
    )


def linkable_records(user, model):
    """The records of ``model`` this user may read."""
    if model is StrategicGoal:
        return goals_visible_to(user)
    return scope_queryset_to_user(model.objects.all(), user)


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
    version_count = serializers.SerializerMethodField()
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

    def get_entity_type(self, obj) -> str | None:
        if obj.content_type_id:
            return f"{obj.content_type.app_label}.{obj.content_type.model}"
        return None

    def get_version_count(self, obj) -> int:
        return len(obj.versions.all())

    def get_latest_version(self, obj) -> int | None:
        latest = obj.latest_version
        return latest.version if latest else None

    def get_latest_filename(self, obj) -> str | None:
        latest = obj.latest_version
        return latest.original_filename if latest else None

    def get_download_url(self, obj) -> str:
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
    file = serializers.FileField(validators=[validate_upload])

    def validate(self, attrs):
        entity_type = attrs.get("entity_type") or ""
        entity_id = attrs.get("entity_id")
        if bool(entity_type) != bool(entity_id):
            raise serializers.ValidationError("Provide both entity_type and entity_id, or neither.")
        if entity_type:
            if entity_type.lower() not in LINKABLE:
                raise serializers.ValidationError(
                    {"entity_type": f"Use one of: {', '.join(sorted(LINKABLE))}."}
                )
            app_label, model = entity_type.lower().split(".")
            attrs["_content_type"] = ContentType.objects.get_by_natural_key(app_label, model)
            records = linkable_records(
                self.context["request"].user, attrs["_content_type"].model_class()
            )
            if not records.filter(pk=entity_id).exists():
                raise serializers.ValidationError({"entity_id": "No such record to link to."})
        return attrs

    @transaction.atomic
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
    file = serializers.FileField(validators=[validate_upload])
