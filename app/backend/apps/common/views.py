from collections import Counter

from django.contrib.contenttypes.models import ContentType
from django.db.models import Count
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from apps.budget.models import BudgetAllocation
from apps.budget.totals import totals_of
from apps.common.years import YEAR, chosen_year
from apps.datacollection.models import IndicatorValue, ReviewStatus
from apps.datacollection.review import values_to_review
from apps.indicators.models import Indicator
from apps.planning.models import Framework, StrategicGoal
from apps.proposals.models import ProjectProposal
from apps.proposals.publication import texts_to_publish
from apps.proposals.years import with_year
from apps.rbac.permissions import scope_queryset_to_user
from apps.rbac.scoping import reviewable_proposals
from apps.reporting.reports import REPORTS, goal_results
from apps.workflow.engine import review_state_ids
from apps.workflow.models import WorkflowInstance

from . import health as health_checks


@extend_schema(responses={200: dict}, auth=[])
@api_view(["GET"])
@permission_classes([AllowAny])
def health(request):
    """For load balancers and monitoring: 503 when the system cannot work."""
    results = health_checks.run(health_checks.ESSENTIAL)
    ok = all(r["ok"] for r in results.values())
    return Response(
        {"status": "ok" if ok else "error", **{name: r["ok"] for name, r in results.items()}},
        status=200 if ok else 503,
    )


@extend_schema(parameters=[YEAR], responses={200: dict})
@api_view(["GET"])
def dashboard_summary(request):
    """Cross-module dashboard metrics, scoped to the caller's ministry.

    With a year: the proposals first submitted in it and the budget of that
    fiscal year. The numbers of goals and indicators, the status of a proposal
    and the open tasks have no history: they are always today's."""
    user = request.user
    year = chosen_year(request)

    goals = scope_queryset_to_user(StrategicGoal.objects.all(), user)
    indicators = scope_queryset_to_user(Indicator.objects.all(), user)
    proposals = scope_queryset_to_user(ProjectProposal.objects.all(), user)
    allocations = scope_queryset_to_user(BudgetAllocation.objects.all(), user)
    of_year = proposals
    if year:
        of_year = with_year(proposals).filter(year=year)
        allocations = allocations.filter(fiscal_year=year)
    counted_ids = set(of_year.values_list("pk", flat=True))

    counts = {
        "strategic_goals": goals.count(),
        "indicators": indicators.count(),
        "proposals": len(counted_ids),
        "allocations": allocations.count(),
    }

    framework_labels = dict(Framework.choices)
    goals_by_framework = [
        {
            "framework": row["framework"],
            "label": framework_labels.get(row["framework"], row["framework"]),
            "count": row["count"],
        }
        for row in goals.values("framework").annotate(count=Count("id")).order_by("framework")
    ]

    ct = ContentType.objects.get_for_model(ProjectProposal)
    instances = WorkflowInstance.objects.filter(
        content_type=ct, object_id__in=proposals.values("id")
    ).select_related("current_state")
    counter: Counter = Counter()
    labels: dict[str, str] = {}
    state_by_obj = {}
    for inst in instances:
        state = inst.current_state
        state_by_obj[inst.object_id] = state
        if inst.object_id in counted_ids:
            counter[state.code] += 1
        labels[state.code] = state.name
    proposals_by_state = [
        {"state": code, "label": labels[code], "count": n} for code, n in counter.most_common()
    ]

    money = totals_of(allocations)
    allocated, spent = money["allocated"], money["spent"]
    budget = {
        "allocated": str(allocated),
        "committed": str(money["committed"]),
        "spent": str(spent),
        "execution_rate": round(float(spent / allocated * 100), 1) if allocated else None,
    }

    # ---- Lifecycle flow + "needs action" cues ----
    # With those of other ministries that a financial officer is asked to review.
    review_pending = WorkflowInstance.objects.filter(
        content_type=ct,
        object_id__in=reviewable_proposals(ProjectProposal.objects.all(), user).values("pk"),
        current_state__in=review_state_ids(),
    ).count()
    approved_ids = [oid for oid, s in state_by_obj.items() if s.is_approved]
    funded_ids = set(
        BudgetAllocation.objects.filter(proposal_id__in=approved_ids).values_list(
            "proposal_id", flat=True
        )
    )
    unfunded = len([i for i in approved_ids if i not in funded_ids])
    revision_ids = [oid for oid, s in state_by_obj.items() if s.code == "revision_requested"]
    revision_mine = (
        proposals.filter(id__in=revision_ids, created_by=user).count() if revision_ids else 0
    )

    indicator_ids = list(indicators.values_list("id", flat=True))
    totals = IndicatorValue.objects.filter(indicator_id__in=indicator_ids, dimension="").exclude(
        status=ReviewStatus.RETURNED
    )
    entered = dict.fromkeys(indicator_ids, False)  # indicator -> has an approved value
    entered_ids = set()
    for indicator_id, value_status in totals.values_list("indicator_id", "status"):
        entered_ids.add(indicator_id)
        entered[indicator_id] |= value_status == ReviewStatus.APPROVED
    tracked = sum(entered.values())
    missing_actuals = len(indicator_ids) - len(entered_ids)
    returned = IndicatorValue.objects.filter(
        status=ReviewStatus.RETURNED, submitted_by=user
    ).count()

    phases = {
        "planning": {"goals": counts["strategic_goals"], "indicators": counts["indicators"]},
        "approval": {"pending": review_pending},
        "allocation": {"allocations": counts["allocations"], "allocated": str(allocated)},
        "implementation": {"available": False},
        "monitoring": {
            "tracked": tracked,
            "total": len(indicator_ids),
            "execution_rate": budget["execution_rate"],
        },
        "evaluation": {"reports": len(REPORTS)},
    }

    candidate_actions = [
        {
            "key": "review",
            "label": "Proposals in review",
            "count": review_pending,
            "href": "/appraisal/proposals",
            "level": "info",
        },
        {
            "key": "unfunded",
            "label": "Approved proposals not yet funded",
            "count": unfunded,
            "href": "/budget",
            "level": "warning",
        },
        {
            "key": "missing_actuals",
            "label": "Indicators with no actuals recorded",
            "count": missing_actuals,
            "href": "/monitoring/progress",
            "level": "info",
        },
        {
            "key": "publication",
            "label": "Project texts waiting to be published",
            "count": texts_to_publish(user),
            "href": "/implementation/projects",
            "level": "info",
        },
        {
            "key": "data_review",
            "label": "Indicator values waiting for your review",
            "count": values_to_review(user).count(),
            "href": "/monitoring/review",
            "level": "warning",
        },
        {
            "key": "data_returned",
            "label": "Your indicator values sent back for correction",
            "count": returned,
            "href": "/monitoring/progress",
            "level": "danger",
        },
        {
            "key": "revision",
            "label": "Your proposals sent back for revision",
            "count": revision_mine,
            "href": "/appraisal/proposals",
            "level": "danger",
        },
    ]
    actions = [a for a in candidate_actions if a["count"] > 0]

    return Response(
        {
            "counts": counts,
            "goals_by_framework": goals_by_framework,
            "proposals_by_state": proposals_by_state,
            "budget": budget,
            "phases": phases,
            "actions": actions,
        }
    )


@extend_schema(
    parameters=[OpenApiParameter("framework", enum=Framework.values, required=True), YEAR],
    responses={200: dict},
)
@api_view(["GET"])
def dashboard_goals(request):
    """The goals of one framework, with how many of their indicators have data
    and their average achievement: the figures of the Strategic Goals report."""
    framework = request.query_params.get("framework")
    if framework not in Framework.values:
        raise ValidationError({"framework": f"Use one of: {', '.join(Framework.values)}."})
    filters = {"framework": framework}
    if year := chosen_year(request):
        filters["year"] = year
    goals = goal_results(request.user, filters)
    return Response({
        "framework": framework,
        "goals": [
            {
                "id": g.id,
                "code": g.code,
                "title": g.title,
                "status": g.status,
                "target_year": g.target_year,
                "ministry": g.ministry.name if g.ministry else None,
                **results,
            }
            for g, results in sorted(goals, key=lambda found: (len(found[0].code), found[0].code))
        ],
    })
