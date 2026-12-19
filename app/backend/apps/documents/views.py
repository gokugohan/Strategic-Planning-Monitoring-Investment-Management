from django.db.models import Max
from django.http import FileResponse
from drf_spectacular.utils import extend_schema
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response

from apps.rbac.matrix import CREATE
from apps.rbac.permissions import ScopedModelViewSet, assert_can_write_ministry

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
        next_version = (document.versions.aggregate(m=Max("version"))["m"] or 0) + 1
        DocumentVersion.objects.create(
            document=document,
            version=next_version,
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
            version = document.versions.filter(version=version_num).first()
        else:
            version = document.latest_version
        if not version:
            return Response({"detail": "No file available."}, status=404)
        return FileResponse(
            version.file.open("rb"),
            as_attachment=True,
            filename=version.original_filename or version.file.name,
        )
