from django.contrib.contenttypes.models import ContentType
from django.db import transaction
from django.db.models import Max, Q
from django.http import FileResponse
from drf_spectacular.utils import extend_schema
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import SAFE_METHODS
from rest_framework.response import Response

from apps.common.models import AuditLog
from apps.common.signals import record_event
from apps.rbac.matrix import CREATE
from apps.rbac.permissions import ScopedModelViewSet, assert_can_write_ministry
from apps.rbac.scoping import FINANCIAL_REVIEWER, documents_under_review, in_region

from .models import Document, DocumentVersion
from .serializers import (
    DocumentCreateSerializer,
    DocumentSerializer,
    DocumentVersionSerializer,
    DocumentVersionUploadSerializer,
)


class DocumentViewSet(ScopedModelViewSet):
    matrix_resource = "document"
    queryset = (
        Document.objects.select_related("ministry", "content_type")
        .prefetch_related("versions")
        .all()
    )
    serializer_class = DocumentSerializer
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    filterset_fields = ["ministry", "category"]
    search_fields = ["title", "description"]

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.method in SAFE_METHODS:
            qs = self._with_shared_goal_documents(qs)
            qs = self._with_documents_under_review(qs)
        # ?entity_type=app_label.model&entity_id=N: documents linked to a record
        entity_type = self.request.query_params.get("entity_type", "")
        entity_id = self.request.query_params.get("entity_id", "")
        if entity_type and entity_id.isdigit() and entity_type.count(".") == 1:
            app_label, model = entity_type.lower().split(".")
            qs = qs.filter(
                content_type__app_label=app_label,
                content_type__model=model,
                object_id=int(entity_id),
            )
        return qs

    def _with_shared_goal_documents(self, scoped):
        """Ministries supporting a goal may read the documents attached to it,
        even though those belong to the lead ministry. Writes are unaffected:
        object permissions still check the document's own ministry."""
        from apps.planning.access import goals_visible_to
        from apps.planning.models import StrategicGoal

        user = self.request.user
        if user.has_national_scope or user.scope_ministry_id is None:
            return scoped
        shared = Q(
            content_type=ContentType.objects.get_for_model(StrategicGoal),
            object_id__in=goals_visible_to(user, as_partner=False).values("pk"),
        )
        return self.queryset.filter(Q(pk__in=scoped.values("pk")) | shared)

    def _with_documents_under_review(self, readable):
        """A financial officer reads the documents of the proposals of other
        ministries that wait for the financial review."""
        user = self.request.user
        if user.has_national_scope or FINANCIAL_REVIEWER not in user.role_codes:
            return readable
        return self.queryset.filter(
            Q(pk__in=readable.values("pk")) | documents_under_review(user)
        )

    def get_serializer_class(self):
        if self.action == "create":
            return DocumentCreateSerializer
        return DocumentSerializer

    @extend_schema(request=DocumentCreateSerializer, responses=DocumentSerializer)
    def create(self, request, *args, **kwargs):
        serializer = DocumentCreateSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        assert_can_write_ministry(
            request.user, "document", CREATE, serializer.validated_data["ministry"].pk
        )
        data = serializer.validated_data
        draft = Document(content_type=data.get("_content_type"), object_id=data["entity_id"])
        region = request.user.limited_region
        if region and not in_region(draft, region):
            raise PermissionDenied("Attach the document to a project of your own municipality.")
        document = serializer.save()
        out = DocumentSerializer(document, context={"request": request})
        return Response(out.data, status=201)

    @extend_schema(request=DocumentVersionUploadSerializer, responses=DocumentSerializer)
    @action(detail=True, methods=["get", "post"])
    def versions(self, request, pk=None):
        document = self.get_object()
        if request.method == "GET":
            return Response(DocumentVersionSerializer(document.versions.all(), many=True).data)
        upload_ser = DocumentVersionUploadSerializer(data=request.data)
        upload_ser.is_valid(raise_exception=True)
        upload = upload_ser.validated_data["file"]
        with transaction.atomic():
            # Locked, so two people uploading at once get different numbers.
            Document.objects.select_for_update().get(pk=document.pk)
            last = DocumentVersion.all_objects.filter(document=document).aggregate(m=Max("version"))
            DocumentVersion.objects.create(
                document=document,
                version=(last["m"] or 0) + 1,
                file=upload,
                original_filename=upload.name,
                content_type=getattr(upload, "content_type", "") or "",
                size=upload.size,
                uploaded_by=request.user,
            )
        # Re-fetch so the prefetched 'versions' cache reflects the new version.
        document = self.get_queryset().get(pk=document.pk)
        return Response(DocumentSerializer(document, context={"request": request}).data, status=201)

    @action(detail=True, methods=["get"])
    def download(self, request, pk=None):
        document = self.get_object()
        version_num = request.query_params.get("version")
        if version_num:
            if not version_num.isdigit():
                raise ValidationError({"version": ["Use a version number."]})
            version = document.versions.filter(version=version_num).first()
        else:
            version = document.latest_version
        if not version:
            return Response({"detail": "No file available."}, status=404)
        record_event(
            AuditLog.Action.DOWNLOAD,
            document._meta.label,
            document.pk,
            {"title": document.title, "version": version.version},
            actor=request.user,
        )
        return FileResponse(
            version.file.open("rb"),
            as_attachment=True,
            filename=version.original_filename or version.file.name,
        )
