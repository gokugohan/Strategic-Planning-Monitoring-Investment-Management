from datetime import timedelta

from celery import shared_task
from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.utils import timezone

from apps.notifications.services import notify
from apps.proposals.models import ProjectProposal
from apps.rbac.scoping import FINANCIAL_REVIEWER, reviewable_proposals
from apps.workflow.engine import allowed_roles, is_maker, next_steps
from apps.workflow.models import WorkflowInstance

User = get_user_model()


def _can_act(instance, proposal):
    """Active people whose role allows the next step and who may read the proposal."""
    roles = {r for t in next_steps(instance) for r in allowed_roles(t)}
    mine = ProjectProposal.objects.filter(pk=proposal.pk)
    people = User.objects.filter(is_active=True, roles__code__in=roles).distinct()
    return {u for u in people if reviewable_proposals(mine, u).exists()}


def ask_for_financial_review(proposal, actor):
    """Tell the financial officers that ``proposal`` now waits for them. Not the
    person who just moved it, nor its author, who may not review it."""
    instance = proposal.instance
    if not any(FINANCIAL_REVIEWER in allowed_roles(t) for t in next_steps(instance)):
        return
    officers = {
        u for u in _can_act(instance, proposal)
        if FINANCIAL_REVIEWER in u.role_codes and u != actor and not is_maker(instance, u)
    }
    notify(
        officers,
        template="proposal_financial_review",
        values={
            "code": proposal.code,
            "title": proposal.title,
            "ministry": proposal.ministry.name,
        },
        category="workflow",
        url="/appraisal/reviews",
        related=proposal,
        email=True,
    )


@shared_task
def remind_stalled_proposals(days=7):
    """Notify the author and whoever can take the next step about proposals stuck in a non-final, non-draft
    workflow state for longer than ``days`` (deadline/SLA reminders, Spec §8.13)."""
    cutoff = timezone.now() - timedelta(days=days)
    ct = ContentType.objects.get_for_model(ProjectProposal)
    stalled = WorkflowInstance.objects.filter(
        content_type=ct,
        current_state__is_final=False,
        current_state__is_initial=False,
        updated_at__lt=cutoff,
    ).select_related("current_state")

    count = 0
    for instance in stalled:
        proposal = instance.content_object
        if proposal is None:
            continue
        recipients = _can_act(instance, proposal)
        if proposal.created_by and proposal.created_by.is_active:
            recipients.add(proposal.created_by)
        notify(
            list(recipients),
            template="proposal_reminder",
            values={
                "code": proposal.code,
                "title": proposal.title,
                "state": instance.current_state.name,
                "state_code": instance.current_state.code,
                "since": timezone.localdate(instance.updated_at),
            },
            level="warning",
            category="deadline",
            url="/appraisal/proposals",
            related=proposal,
            email=True,
        )
        count += 1
    return count
