from datetime import timedelta

from celery import shared_task
from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.utils import timezone

from apps.notifications.services import notify
from apps.proposals.models import ProjectProposal
from apps.workflow.models import WorkflowInstance

User = get_user_model()

# Roles that act on a proposal in review.
REVIEWER_ROLES = ["reviewer", "mpie_planner", "approver"]


@shared_task
def remind_stalled_proposals(days=7):
    """Notify authors + reviewers about proposals stuck in a non-final, non-draft
    workflow state for longer than ``days`` (deadline/SLA reminders, Spec §8.13)."""
    cutoff = timezone.now() - timedelta(days=days)
    ct = ContentType.objects.get_for_model(ProjectProposal)
    stalled = WorkflowInstance.objects.filter(
        content_type=ct,
        current_state__is_final=False,
        current_state__is_initial=False,
        updated_at__lt=cutoff,
    ).select_related("current_state")

    reviewers = list(User.objects.filter(roles__code__in=REVIEWER_ROLES).distinct())
    count = 0
    for instance in stalled:
        proposal = instance.content_object
        if proposal is None:
            continue
        recipients = set(reviewers)
        if proposal.created_by:
            recipients.add(proposal.created_by)
        notify(
            list(recipients),
            title=f"Reminder: {proposal.code} awaiting action",
            message=(
                f"'{proposal.title}' has been in {instance.current_state.name} "
                f"since {instance.updated_at.date()}."
            ),
            level="warning",
            category="deadline",
            url="/appraisal/proposals",
            related=proposal,
            email=True,
        )
        count += 1
    return count
