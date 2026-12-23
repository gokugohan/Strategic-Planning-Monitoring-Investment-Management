from datetime import timedelta

from celery import shared_task
from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.utils import timezone

from apps.notifications.services import notify
from apps.proposals.models import ProjectProposal
from apps.rbac.scoping import FINANCIAL_REVIEWER, reviewable_proposals
from apps.workflow.engine import FINAL_APPROVER, allowed_roles, is_maker, next_steps
from apps.workflow.models import WorkflowInstance, WorkflowTransition

User = get_user_model()

REVIEWER = "reviewer"
NATIONAL_PLANNER = "mpie_planner"


def _can_act(instance, proposal):
    """Active people whose role allows the next step and who may read the proposal."""
    roles = {r for t in next_steps(instance) for r in allowed_roles(t)}
    mine = ProjectProposal.objects.filter(pk=proposal.pk)
    people = User.objects.filter(is_active=True, roles__code__in=roles).distinct()
    return {u for u in people if reviewable_proposals(mine, u).exists()}


def _onward_steps(state) -> list[WorkflowTransition]:
    """Review steps that move a proposal on from ``state``, not those that
    reject it or send it back."""
    return [
        t for t in WorkflowTransition.objects.filter(source_state=state, maker_allowed=False)
        .select_related("target_state")
        if t.target_state.is_approved
        or not (
            t.target_state.is_final
            or t.target_state.outgoing_transitions.filter(maker_allowed=True).exists()
        )
    ]


def _roles_asked(state) -> set[str]:
    """Roles whose work it is to move a proposal on from ``state``. The Approver
    may stand in for other reviewers, so is asked for the final approval, or if
    no one else is."""
    onward = _onward_steps(state)
    roles = {r for t in onward for r in allowed_roles(t)}
    asked = roles & {REVIEWER, FINANCIAL_REVIEWER}
    if FINAL_APPROVER in roles and (not asked or any(t.target_state.is_approved for t in onward)):
        asked.add(FINAL_APPROVER)
    return asked


def ask_for_review(proposal, actor, previous_state):
    """Tell the reviewers, financial officers or Approvers that ``proposal`` now
    waits for them; not again if it was already with the same role. Neither the
    person who just moved it nor its author, who may not review it, is told.
    Without a reviewer who can take it, the national planners are asked."""
    instance = proposal.instance
    state = instance.current_state
    roles = _roles_asked(state) - _roles_asked(previous_state)
    if not roles:
        return
    able = {u for u in _can_act(instance, proposal) if not is_maker(instance, u)}
    if (
        REVIEWER in roles
        and not any(REVIEWER in u.role_codes for u in able)
        and any(NATIONAL_PLANNER in allowed_roles(t) for t in _onward_steps(state))
    ):
        roles.add(NATIONAL_PLANNER)
    people = {u for u in able if u.role_codes & roles and u != actor}
    deciding = next_steps(instance).filter(target_state__is_approved=True).exists()
    approvers = {
        u for u in people if deciding and FINAL_APPROVER in roles & u.role_codes
    }
    for recipients, template in (
        (approvers, "proposal_final_approval"),
        (people - approvers, "proposal_review"),
    ):
        notify(
            recipients,
            template=template,
            values={
                "code": proposal.code,
                "title": proposal.title,
                "ministry": proposal.ministry.name,
                "state": state.name,
                "state_code": state.code,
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
