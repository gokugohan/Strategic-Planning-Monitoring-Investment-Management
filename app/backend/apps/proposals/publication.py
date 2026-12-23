"""Publishing approved projects (Spec §8.7 "Published", SRS §8 Publication).

* The ministry writes a short text for the public; the description, the costs,
  the exact place, scores, comments, documents and names stay internal.
* Somebody with the national publishing permission, who neither wrote the text
  nor the proposal, publishes it. No role is exempt.
* Changing the text takes the project off the public pages until it is published
  again. Withdrawing it needs a reason.
"""

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.history import change_reason
from apps.common.serializers import actor_name
from apps.rbac.matrix import EDIT, write_rule
from apps.rbac.permissions import assert_can_write_ministry
from apps.rbac.scoping import in_region, is_hidden_from_donor, scope_queryset_to_user
from apps.workflow.engine import is_maker

from .models import ProjectProposal, ProjectPublication


def current_publications():
    """Texts of projects that are still approved and not deleted."""
    return ProjectPublication.objects.filter(
        project__is_deleted=False, project__workflow__current_state__is_approved=True
    )


def published_projects():
    """What the public may see."""
    return (
        current_publications()
        .filter(published_at__isnull=False)
        .select_related("project__ministry", "project__municipality")
        .order_by("project__code")
    )


def texts_to_publish(user) -> int:
    if write_rule(user, "publication", EDIT) is None:
        return 0
    return current_publications().filter(published_at=None).exclude(prepared_by=user).count()


class PublicTextInput(serializers.Serializer):
    summary = serializers.CharField(max_length=2000)


class PublicationActionInput(serializers.Serializer):
    action = serializers.ChoiceField(choices=["publish", "withdraw"])
    reason = serializers.CharField(required=False, allow_blank=True)


def _may_write(user, project) -> bool:
    rule = write_rule(user, "project_monitoring", EDIT)
    return bool(
        rule
        and (rule.scope == "national" or project.ministry_id == user.ministry_id)
        and (user.limited_region is None or in_region(project, user.limited_region))
    )


def _is_involved(user, project, publication) -> bool:
    return publication.prepared_by_id == user.pk or is_maker(project.instance, user)


class ProjectPublicationView(APIView):
    def _project(self, request, pk):
        project = get_object_or_404(
            scope_queryset_to_user(
                ProjectProposal.objects.filter(workflow__current_state__is_approved=True),
                request.user,
            ).distinct(),
            pk=pk,
        )
        if is_hidden_from_donor(request.user, project):
            raise PermissionDenied("Your role does not allow this action.")
        return project

    def _answer(self, request, project):
        user = request.user
        publication = ProjectPublication.objects.filter(project=project).first()
        may_publish = write_rule(user, "publication", EDIT) is not None
        involved = bool(publication and _is_involved(user, project, publication))
        return Response(
            {
                "summary": publication.summary if publication else "",
                "prepared_by": actor_name(publication.prepared_by) if publication else None,
                "prepared_at": publication and publication.prepared_at,
                "published_by": actor_name(publication.published_by) if publication else None,
                "published_at": publication and publication.published_at,
                "can_write": _may_write(user, project),
                "can_publish": may_publish and publication is not None and not involved,
                "can_withdraw": may_publish,
                "needs_other_publisher": may_publish and involved,
            }
        )

    @extend_schema(responses={200: dict})
    def get(self, request, pk):
        return self._answer(request, self._project(request, pk))

    @extend_schema(request=PublicTextInput, responses={200: dict})
    @transaction.atomic
    def put(self, request, pk):
        project = self._project(request, pk)
        assert_can_write_ministry(request.user, "project_monitoring", EDIT, project.ministry_id)
        if not _may_write(request.user, project):
            raise PermissionDenied("Your role does not allow this action.")
        data = PublicTextInput(data=request.data)
        data.is_valid(raise_exception=True)
        publication = (
            ProjectPublication.all_objects.select_for_update().filter(project=project).first()
            or ProjectPublication(project=project)
        )
        if publication.is_deleted or publication.summary != data.validated_data["summary"]:
            publication.summary = data.validated_data["summary"]
            publication.prepared_by, publication.prepared_at = request.user, timezone.now()
            publication.published_by = publication.published_at = None
            publication.is_deleted, publication.deleted_at = False, None
            publication.save()
        return self._answer(request, project)

    @extend_schema(request=PublicationActionInput, responses={200: dict})
    @transaction.atomic
    def post(self, request, pk):
        project = self._project(request, pk)
        assert_can_write_ministry(request.user, "publication", EDIT, project.ministry_id)
        data = PublicationActionInput(data=request.data)
        data.is_valid(raise_exception=True)
        publication = ProjectPublication.objects.select_for_update().filter(project=project).first()
        if publication is None:
            raise ValidationError({"detail": "Write the text for the public first."})
        if data.validated_data["action"] == "publish":
            if _is_involved(request.user, project, publication):
                raise PermissionDenied(
                    "You wrote this text or the proposal, so another person must publish it."
                )
            publication.published_by, publication.published_at = request.user, timezone.now()
        else:
            publication._change_reason = change_reason(
                request, required=True, message="Say why the project is withdrawn."
            )
            publication.published_by = publication.published_at = None
        publication.save()
        return self._answer(request, project)
