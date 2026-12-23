"""Investment project registry and implementation tracking (Spec §8.9)."""

from django.db.models import DecimalField, OuterRef, Prefetch, Subquery, Sum, Value
from django.db.models.functions import Coalesce
from drf_spectacular.utils import extend_schema

from apps.budget.models import BudgetAllocation, Commitment, Expenditure
from apps.common.history import HistoryMixin
from apps.common.years import YEAR, chosen_year
from apps.rbac.permissions import ScopedModelViewSet, scope_queryset_to_user

from .models import ProgressReport, ProjectMilestone, ProjectProposal
from .project_serializers import (
    ProgressReportSerializer,
    ProjectMilestoneSerializer,
    ProjectSerializer,
)
from .years import active_in


def _total(qs, group_by):
    """Correlated SUM of ``amount``, so the two totals do not multiply each
    other's rows as joins would."""
    return Coalesce(
        Subquery(qs.values(group_by).annotate(t=Sum("amount")).values("t")[:1]),
        Value(0),
        output_field=DecimalField(max_digits=18, decimal_places=2),
    )


def approved_projects(user, year=None):
    """Approved proposals the user may read, with the budget and spending the
    user may read, of one fiscal year or of all."""
    visible = scope_queryset_to_user(BudgetAllocation.objects.all(), user)
    if year:
        visible = visible.filter(fiscal_year=year)
    allocations = visible.filter(proposal=OuterRef("pk"))
    expenditures = Expenditure.objects.filter(
        allocation__proposal=OuterRef("pk"), allocation__in=visible
    )
    commitments = Commitment.objects.filter(
        allocation__proposal=OuterRef("pk"), allocation__in=visible
    )
    return scope_queryset_to_user(
        ProjectProposal.objects.filter(workflow__current_state__is_approved=True)
        .distinct()
        .select_related("ministry", "program", "municipality", "publication")
        .prefetch_related(
            "workflow",
            "workflow__current_state",
            Prefetch("milestones", queryset=ProjectMilestone.objects.order_by("due_date")),
        )
        .annotate(
            allocated_total=_total(allocations, "proposal"),
            spent_total=_total(expenditures, "allocation__proposal"),
            committed_total=_total(commitments, "allocation__proposal")
            - _total(expenditures.filter(commitment__isnull=False), "allocation__proposal"),
        ),
        user,
    )


class ProjectViewSet(HistoryMixin, ScopedModelViewSet):
    """Approved proposals as investment projects. Projects are not created or
    deleted here: they come from the approval workflow."""

    matrix_resource = "project_monitoring"
    serializer_class = ProjectSerializer
    http_method_names = ["get", "patch", "head", "options"]
    filterset_fields = ["ministry", "stage", "municipality", "program"]
    search_fields = ["code", "title"]
    ordering_fields = ["code", "title", "planned_end", "physical_progress"]

    def get_queryset(self):
        """``year`` on the list: the projects active in it, with its money."""
        year = chosen_year(self.request) if self.action == "list" else None
        projects = approved_projects(self.request.user, year)
        return projects.filter(active_in(year)) if year else projects

    @extend_schema(parameters=[YEAR])
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)


class _ProjectChildViewSet(HistoryMixin, ScopedModelViewSet):
    matrix_resource = "project_monitoring"
    ministry_scope_field = "project__ministry"
    filterset_fields = ["project"]


class ProjectMilestoneViewSet(_ProjectChildViewSet):
    queryset = ProjectMilestone.objects.select_related("project").all()
    serializer_class = ProjectMilestoneSerializer
    ordering_fields = ["due_date"]


class ProgressReportViewSet(_ProjectChildViewSet):
    queryset = ProgressReport.objects.select_related("project", "recorded_by").all()
    serializer_class = ProgressReportSerializer
    ordering_fields = ["report_date"]

    def perform_create(self, serializer):
        self.scoped_save(serializer, recorded_by=self.request.user)
