"""What a year means for proposals and projects.

* A proposal belongs to the year it was first submitted; a draft, which has not
  been submitted, to the year it was created.
* A project belongs to every year in which it was active, from its own dates:
  the actual ones where known, otherwise the planned ones. Without a start (or
  end) date nothing says that it had not begun (or was over), so it is included;
  the pages mark it as having no dates. A project whose planned end has passed
  without an actual end is still running.
"""

from django.contrib.contenttypes.models import ContentType
from django.db.models import Exists, IntegerField, OuterRef, Q, Subquery
from django.db.models.functions import Coalesce, ExtractYear
from django.utils import timezone

from apps.workflow.models import WorkflowTransitionLog

from .models import ProjectProposal


def _steps():
    return WorkflowTransitionLog.objects.filter(
        instance__content_type=ContentType.objects.get_for_model(ProjectProposal),
        instance__object_id=OuterRef("pk"),
        from_state__is_initial=True,
    ).order_by("created_at", "pk")


def with_year(proposals):
    """``proposals`` with ``year`` and ``was_submitted``."""
    zone = timezone.get_current_timezone()
    submitted = _steps().annotate(y=ExtractYear("created_at", tzinfo=zone)).values("y")[:1]
    return proposals.annotate(
        year=Coalesce(
            Subquery(submitted, output_field=IntegerField()),
            ExtractYear("created_at", tzinfo=zone),
        ),
        was_submitted=Exists(_steps()),
    )


def active_in(year: int) -> Q:
    """Condition on a project: active at any time in ``year``."""
    started = (
        Q(actual_start__year__lte=year)
        | Q(actual_start=None, planned_start__year__lte=year)
        | Q(actual_start=None, planned_start=None)
    )
    not_over = Q(planned_end__year__gte=year) | Q(planned_end=None)
    if year <= timezone.localdate().year:
        not_over = Q()  # no actual end: still running today
    return started & (Q(actual_end__year__gte=year) | (Q(actual_end=None) & not_over))


def lacks_dates(project) -> bool:
    """Whether its years cannot be told from its dates alone."""
    return not (project.actual_start or project.planned_start) or not (
        project.actual_end or project.planned_end
    )
