"""Deleted records: list, restore, remove for good."""

from django.apps import apps
from django.core.exceptions import ValidationError as InvalidRecord
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.viewsets import ViewSet

from apps.rbac.permissions import IsSystemAdmin

from .models import SoftDeleteModel
from .serializers import actor_name

LABELS = {
    "Program": "Programme",
    "ProjectProposal": "Project proposal",
}


def deletable_models() -> dict:
    """{"app.Model": model} of every model that keeps its deleted records."""
    return {m._meta.label: m for m in apps.get_models() if issubclass(m, SoftDeleteModel)}


def label_of(model) -> str:
    name = LABELS.get(model.__name__) or model._meta.verbose_name
    return name[:1].upper() + name[1:]


def display_name(obj) -> str:
    for attr in ("name", "title", "code", "original_filename"):
        if value := getattr(obj, attr, None):
            return str(value)
    return str(obj)


class DeletedRecordInput(serializers.Serializer):
    entity_model = serializers.CharField()
    id = serializers.IntegerField()

    def validate_entity_model(self, value):
        model = deletable_models().get(value)
        if model is None:
            raise serializers.ValidationError("Unknown record type.")
        return model


class RecycleBinViewSet(ViewSet):
    permission_classes = [IsSystemAdmin]

    @extend_schema(responses={200: dict})
    def list(self, request):
        wanted = request.query_params.get("entity", "").lower()
        results, types = [], []
        for path, model in deletable_models().items():
            label = label_of(model)
            types.append(label)
            if wanted and label.lower() != wanted:
                continue
            deleted = model._base_manager.filter(is_deleted=True).select_related("deleted_by")
            results += [
                {
                    "id": obj.pk,
                    "entity_type": label,
                    "entity_model": path,
                    "display_name": display_name(obj),
                    "deleted_at": obj.deleted_at,
                    "deleted_by": actor_name(obj.deleted_by),
                    "deleted_by_email": obj.deleted_by.email if obj.deleted_by else None,
                }
                for obj in deleted
            ]
        results.sort(key=lambda r: (r["deleted_at"] is not None, r["deleted_at"]), reverse=True)
        return Response({"count": len(results), "types": sorted(types), "results": results})

    def _record(self, request):
        data = DeletedRecordInput(data=request.data)
        data.is_valid(raise_exception=True)
        model = data.validated_data["entity_model"]
        return get_object_or_404(
            model._base_manager.select_for_update(of=("self",)),
            pk=data.validated_data["id"],
            is_deleted=True,
        )

    @extend_schema(request=DeletedRecordInput, responses={200: dict})
    @action(detail=False, methods=["post"])
    def restore(self, request):
        try:
            with transaction.atomic():
                obj = self._record(request)
                obj.restore()
        except InvalidRecord as exc:
            raise ValidationError({"detail": exc.messages[0]}) from exc
        except IntegrityError as exc:
            raise ValidationError(
                {"detail": "A record with the same code or period exists now. Change or delete it first."}
            ) from exc
        return Response({"status": "restored", "display_name": display_name(obj)})

    @extend_schema(request=DeletedRecordInput, responses={200: dict})
    @action(detail=False, methods=["post"], url_path="hard-delete")
    def hard_delete(self, request):
        if not request.user.is_superuser:
            raise PermissionDenied("Only superusers can permanently delete records.")
        try:
            with transaction.atomic():
                self._record(request).hard_delete()
        except ProtectedError as exc:
            raise ValidationError(
                {"detail": "Other records still refer to this one, so it cannot be removed for good."}
            ) from exc
        return Response({"status": "permanently_deleted"})
