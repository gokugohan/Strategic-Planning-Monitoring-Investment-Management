"""Which records a person may read (Spec §7.1, §7.2).

Three limits, combined here so that every page, export, total and document
follows the same rules:

* **Ministry.** Ministry roles read their own ministry; national roles read all.
* **Funding.** A development partner (donor_viewer) reads only what comes from
  the funding sources linked to the account: approved projects with a budget
  from them, those budget lines and their spending, the documents attached to
  either, and the programmes, indicators and goals they serve. Without a linked
  source, or for a kind of record not listed below, nothing.
* **Municipality.** An account with a municipality reads, of the records tied
  to a place, only those of that municipality. Plans and national figures, which
  have no place, stay readable but cannot be changed (see ``in_region``).

One exception, for the proposal pages only (``reviewable_proposals``): a
financial officer also reads the proposals of other ministries while these wait
for the financial review.
"""

from django.contrib.contenttypes.models import ContentType
from django.db.models import Prefetch, Q

from .matrix import has_internal_access


def scope_queryset_to_user(qs, user, ministry_field="ministry"):
    """Restrict ``qs`` to what ``user`` may read. ``ministry_field`` is the path
    to the ministry, e.g. "indicator__ministry"."""
    if not has_internal_access(user):
        return qs.none()
    parent, _, rest = ministry_field.partition("__")
    if rest:
        if user.has_national_scope and user.limited_region is None:
            return qs
        parents = qs.model._meta.get_field(parent).related_model.objects.all()
        qs = qs.filter(**{f"{parent}__in": scope_queryset_to_user(parents, user, rest).values("pk")})
        return _limited(qs, user)
    if not user.has_national_scope:
        allowed = Q(pk__in=[])
        if user.scope_ministry_id:
            allowed |= Q(**{f"{ministry_field}_id": user.scope_ministry_id})
        if user.is_donor:
            allowed |= Q(pk__in=funded(qs.model, user).values("pk"))
        qs = qs.filter(allowed)
    return _limited(qs, user)


# --- financial review ----------------------------------------------------------

FINANCIAL_REVIEWER = "financial_officer"


def reviewable_proposals(qs, user):
    """``qs`` of proposals for the pages where they are read and reviewed: what
    the user may read anyway and, for a financial officer, those of any ministry
    that now wait for a step of that role. Reports and totals keep to
    ``scope_queryset_to_user``, and nothing here allows a change."""
    from apps.workflow.models import WorkflowTransition

    own = scope_queryset_to_user(qs, user)
    if FINANCIAL_REVIEWER not in user.role_codes or user.has_national_scope:
        return own
    waiting = WorkflowTransition.objects.filter(
        required_roles__contains=[FINANCIAL_REVIEWER],
        maker_allowed=False,
        target_state__is_approved=False,
    )
    in_review = qs.model.objects.filter(
        workflow__current_state__in=waiting.values("source_state")
    )
    return qs.filter(
        Q(pk__in=own.values("pk")) | Q(pk__in=_limited(in_review, user).values("pk"))
    )


def documents_under_review(user) -> Q:
    """Documents attached to a proposal from ``reviewable_proposals``."""
    from apps.proposals.models import ProjectProposal

    return _attached_to(
        ProjectProposal, reviewable_proposals(ProjectProposal.objects.all(), user)
    )


# --- funding ------------------------------------------------------------------


def funded(model, user):
    """The records of ``model`` paid for, or served, by the user's sources."""
    from apps.budget.models import BudgetAllocation
    from apps.documents.models import Document
    from apps.indicators.models import Indicator
    from apps.planning.models import Objective, Outcome, Program, StrategicGoal
    from apps.proposals.models import ProjectProposal

    allocations = BudgetAllocation.objects.filter(funding_source__in=user.funding_sources.all())
    projects = ProjectProposal.objects.filter(
        pk__in=allocations.values("proposal"), workflow__current_state__is_approved=True
    )
    programmes = Program.objects.filter(
        Q(pk__in=allocations.values("program")) | Q(pk__in=projects.values("program"))
    )
    objectives = Objective.objects.filter(pk__in=programmes.values("objective"))
    outcomes = Outcome.objects.filter(pk__in=objectives.values("outcome"))
    if model is BudgetAllocation:
        return allocations
    if model is ProjectProposal:
        return projects
    if model is Program:
        return programmes
    if model is Objective:
        return objectives
    if model is Outcome:
        return outcomes
    if model is Indicator:
        return Indicator.objects.filter(program__in=programmes)
    if model is StrategicGoal:
        return StrategicGoal.objects.filter(
            Q(pk__in=outcomes.values("goal"))
            | Q(pk__in=Indicator.objects.filter(program__in=programmes).values("goal"))
        )
    if model is Document:
        return Document.objects.filter(
            _attached_to(ProjectProposal, projects) | _attached_to(BudgetAllocation, allocations)
        )
    return model._default_manager.none()


def _attached_to(model, records) -> Q:
    return Q(
        content_type=ContentType.objects.get_for_model(model), object_id__in=records.values("pk")
    )


def is_hidden_from_donor(user, record) -> bool:
    """``User.reads_as_donor`` for a record that has a ministry, or whose
    parent (indicator, project, goal) has one."""
    for name in ("indicator", "project", "goal", "allocation"):
        if not hasattr(record, "ministry_id"):
            record = getattr(record, name, record)
    return user.reads_as_donor(getattr(record, "ministry_id", None))


# --- municipality, and values that a partner may not see yet ------------------


def _limited(qs, user):
    """Leave out records of other municipalities and, for a development
    partner, indicator values that are not approved."""
    from apps.budget.models import BudgetAllocation
    from apps.datacollection.models import IndicatorValue
    from apps.documents.models import Document
    from apps.proposals.models import ProjectProposal

    if qs.model is IndicatorValue and user.is_donor and not user.has_national_scope:
        qs = qs.filter(
            Q(status="approved") | Q(indicator__ministry_id=user.scope_ministry_id or 0)
        )
    region = user.limited_region
    if region is None:
        return qs
    projects = ProjectProposal.objects.filter(municipality=region)
    if qs.model is ProjectProposal:
        return qs.filter(municipality=region)
    if qs.model is BudgetAllocation:
        return qs.filter(proposal__in=projects)
    if qs.model is IndicatorValue:
        return qs.filter(~Q(dimension="municipality") | Q(category=region.code))
    if qs.model is Document:
        allocations = BudgetAllocation.objects.filter(proposal__in=projects)
        placed = Q(
            content_type__in=ContentType.objects.get_for_models(
                ProjectProposal, BudgetAllocation
            ).values()
        )
        return qs.filter(
            Q(content_type=None)
            | ~placed
            | _attached_to(ProjectProposal, projects)
            | _attached_to(BudgetAllocation, allocations)
        )
    return qs


def in_region(record, region) -> bool:
    """Whether ``record`` is tied to ``region``, so that an account limited to
    this municipality may change it. Anything without a place is not."""
    from apps.budget.models import BudgetAllocation, Commitment, Expenditure
    from apps.datacollection.models import IndicatorValue
    from apps.documents.models import Document
    from apps.proposals.models import ProgressReport, ProjectMilestone, ProjectProposal

    if isinstance(record, ProjectProposal):
        return record.municipality_id == region.pk
    if isinstance(record, BudgetAllocation):
        return record.proposal is not None and in_region(record.proposal, region)
    if isinstance(record, Commitment | Expenditure):
        return in_region(record.allocation, region)
    if isinstance(record, ProjectMilestone | ProgressReport):
        return in_region(record.project, region)
    if isinstance(record, IndicatorValue):
        return record.dimension == "municipality" and record.category == region.code
    if isinstance(record, Document):
        return record.content_object is not None and in_region(record.content_object, region)
    return False


def readable_values(user, lookup="values") -> Prefetch:
    """Prefetch of an indicator's values, limited to what ``user`` may read."""
    from apps.datacollection.models import IndicatorValue

    return Prefetch(lookup, queryset=_limited(IndicatorValue.objects.all(), user))
