from django.contrib.contenttypes.models import ContentType
from django.db import transaction as db_transaction
from django.db.models import Count, OuterRef, Subquery, Sum
from drf_spectacular.utils import extend_schema
from rest_framework.decorators import action
from rest_framework.exceptions import APIException, PermissionDenied
from rest_framework.response import Response

from apps.common.years import YEAR, chosen_year
from apps.notifications.services import notify
from apps.rbac.permissions import ScopedModelViewSet
from apps.rbac.scoping import is_hidden_from_donor, reviewable_proposals
from apps.workflow.engine import (
    TransitionError,
    lock_for_edit,
    perform_transition,
    start_workflow,
)
from apps.workflow.models import WorkflowInstance
from apps.workflow.serializers import (
    TransitionInputSerializer,
    WorkflowTransitionLogSerializer,
)

from . import appraisal
from .models import ProjectProposal
from .serializers import ProjectProposalSerializer
from .tasks import ask_for_review
from .years import with_year


def _level_for_state(state):
    if state.is_approved:
        return "success"
    if state.code == "rejected":
        return "error"
    if state.code == "revision_requested":
        return "warning"
    return "info"


class ProposalLocked(APIException):
    status_code = 409
    default_code = "proposal_locked"
    default_detail = (
        "This proposal has been submitted and can no longer be changed. "
        "It can be edited again only if a reviewer requests a revision."
    )


class ProjectProposalViewSet(ScopedModelViewSet):
    queryset = (
        ProjectProposal.objects.select_related("ministry", "program", "municipality")
        .prefetch_related("workflow", "workflow__current_state")
        .all()
    )
    serializer_class = ProjectProposalSerializer
    matrix_resource = "proposal"
    owner_field = "created_by"  # data providers may edit only their own proposals
    # Approve/reject/revise: the workflow engine checks each transition's required_roles.
    # Scores: see appraisal.py.
    delegated_actions = ("transition", "appraise")
    filterset_fields = ["ministry", "program", "municipality"]
    search_fields = ["code", "title", "description"]
    ordering_fields = [
        "code",
        "title",
        "ministry__name",
        "estimated_cost",
        "priority_score",
        "status",
        "created_at",
    ]

    # Where a proposal is read and reviewed; the map and the totals are not.
    review_actions = ("list", "retrieve", "transition", "history", "appraise")

    def get_queryset(self):
        if self.action in self.review_actions:
            return reviewable_proposals(self.queryset.all(), self.request.user)
        return super().get_queryset()

    def filter_queryset(self, queryset):
        """``year`` on the list: first submitted in it (a draft: created)."""
        if self.action == "list":
            instance = WorkflowInstance.objects.filter(
                content_type=ContentType.objects.get_for_model(ProjectProposal),
                object_id=OuterRef("pk"),
            )
            # The place of its state in the workflow, to sort by.
            queryset = queryset.annotate(status=Subquery(instance.values("current_state__order")))
        queryset = super().filter_queryset(queryset)
        year = chosen_year(self.request) if self.action == "list" else None
        return with_year(queryset).filter(year=year) if year else queryset

    @extend_schema(parameters=[YEAR])
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

    def perform_create(self, serializer):
        proposal = self.scoped_save(serializer, created_by=self.request.user)
        start_workflow(proposal, "project_proposal")

    @staticmethod
    def _require_unlocked(proposal):
        """What was reviewed must stay what was submitted: no role is exempt."""
        if not lock_for_edit(proposal.instance):
            raise ProposalLocked()

    @db_transaction.atomic
    def perform_update(self, serializer):
        self._require_unlocked(serializer.instance)
        super().perform_update(serializer)

    @db_transaction.atomic
    def perform_destroy(self, instance):
        self._require_unlocked(instance)
        super().perform_destroy(instance)

    @extend_schema(request=TransitionInputSerializer, responses=ProjectProposalSerializer)
    @action(detail=True, methods=["post"])
    def transition(self, request, pk=None):
        proposal = self.get_object()
        instance = proposal.instance
        if not instance:
            return Response({"detail": "No workflow attached to this proposal."}, status=400)
        payload = TransitionInputSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        try:
            perform_transition(
                instance,
                payload.validated_data["transition"],
                request.user,
                payload.validated_data.get("comment", ""),
            )
        except TransitionError as exc:
            return Response({"detail": str(exc), "code": exc.code}, status=400)

        # Notify the proposal author of the new status (skip if author is the actor).
        state = instance.current_state
        if proposal.created_by_id and proposal.created_by_id != request.user.id:
            comment = payload.validated_data["comment"].strip()
            notify(
                proposal.created_by,
                template="proposal_status_comment" if comment else "proposal_status",
                values={
                    "code": proposal.code,
                    "title": proposal.title,
                    "state": state.name,
                    "state_code": state.code,
                    "comment": comment,
                },
                level=_level_for_state(state),
                category="workflow",
                url="/appraisal/proposals",
                related=proposal,
                email=True,
            )
        ask_for_review(proposal, request.user, instance.logs.latest("pk").from_state)
        return Response(self.get_serializer(proposal).data)

    @extend_schema(responses=WorkflowTransitionLogSerializer(many=True))
    @action(detail=True, methods=["get"])
    def history(self, request, pk=None):
        proposal = self.get_object()
        if is_hidden_from_donor(request.user, proposal):
            raise PermissionDenied("Your role does not allow this action.")
        instance = proposal.instance
        logs = instance.logs.all() if instance else []
        return Response(WorkflowTransitionLogSerializer(logs, many=True).data)

    @extend_schema(request=appraisal.AppraisalInput, responses={200: dict})
    @action(detail=True, methods=["get", "put"], url_path="appraisal")
    def appraise(self, request, pk=None):
        """The reviewers' scores; PUT saves those of the signed-in reviewer."""
        proposal = self.get_object()
        if request.method == "PUT":
            appraisal.save(proposal, request.user, request.data)
        return Response(appraisal.overview(proposal, request.user))

    @extend_schema(request=None, responses=ProjectProposalSerializer)
    @action(detail=True, methods=["post"])
    def set_location(self, request, pk=None):
        """Geo-tag the proposal from {latitude, longitude}."""
        proposal = self.get_object()
        try:
            lat = float(request.data["latitude"])
            lng = float(request.data["longitude"])
        except (KeyError, TypeError, ValueError):
            return Response(
                {"detail": "Numeric 'latitude' and 'longitude' are required."}, status=400
            )
        if not (-90 <= lat <= 90 and -180 <= lng <= 180):
            return Response({"detail": "Coordinates out of range."}, status=400)
        with db_transaction.atomic():
            self._require_unlocked(proposal)
            proposal.latitude = lat
            proposal.longitude = lng
            proposal.save(update_fields=["latitude", "longitude", "updated_at"])
        return Response(self.get_serializer(proposal).data)

    @extend_schema(responses={200: dict})
    @action(detail=False, methods=["get"])
    def geojson(self, request):
        """GeoJSON FeatureCollection of geo-tagged proposals (scoped) for maps."""
        qs = self.filter_queryset(self.get_queryset()).filter(
            latitude__isnull=False, longitude__isnull=False
        )
        features = []
        for proposal in qs:
            instance = proposal.instance
            features.append(
                {
                    "type": "Feature",
                    "geometry": {
                        "type": "Point",
                        "coordinates": [float(proposal.longitude), float(proposal.latitude)],
                    },
                    "properties": {
                        "id": proposal.id,
                        "code": proposal.code,
                        "title": proposal.title,
                        "ministry": proposal.ministry.name,
                        "municipality_id": proposal.municipality_id,
                        "status": instance.current_state.name if instance else None,
                    },
                }
            )
        return Response({"type": "FeatureCollection", "features": features})

    @extend_schema(responses={200: dict})
    @action(detail=False, methods=["get"])
    def municipality_spending(self, request):
        """Aggregated budget spending per municipality for GIS choropleth analysis."""
        qs = self.filter_queryset(self.get_queryset())
        # Count proposals per municipality
        by_municipality = (
            qs.exclude(municipality__isnull=True)
            .values("municipality_id", "municipality__name")
            .annotate(
                proposal_count=Count("id"),
                total_estimated=Sum("estimated_cost"),
            )
            .order_by("-proposal_count")
        )
        results = [
            {
                "municipality_id": row["municipality_id"],
                "municipality_name": row["municipality__name"],
                "proposal_count": row["proposal_count"],
                "total_estimated_cost": str(row["total_estimated"] or 0),
            }
            for row in by_municipality
        ]
        return Response({"results": results})
