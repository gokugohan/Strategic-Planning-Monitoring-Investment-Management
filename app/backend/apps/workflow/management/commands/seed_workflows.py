from django.core.management.base import BaseCommand
from django.db import transaction

from apps.workflow.models import WorkflowDefinition, WorkflowState, WorkflowTransition

# Project-proposal approval pipeline (Spec §8.7: technical → financial → ministerial final approval).
STATES = [
    # code, name, order, is_initial, is_final, is_approved
    ("draft", "Draft", 0, True, False, False),
    ("submitted", "Submitted", 1, False, False, False),
    ("technical_review", "Technical Review", 2, False, False, False),
    ("financial_review", "Financial Review", 3, False, False, False),
    ("final_approval", "Final Approval", 4, False, False, False),
    ("revision_requested", "Revision Requested", 5, False, False, False),
    ("approved", "Approved", 6, False, True, True),
    ("rejected", "Rejected", 7, False, True, False),
]

# code, name, source, target, required_roles
TRANSITIONS = [
    ("submit", "Submit for review", "draft", "submitted", ["sector_planner", "data_provider"]),
    (
        "start_technical",
        "Begin technical review",
        "submitted",
        "technical_review",
        ["reviewer", "mpie_planner"],
    ),
    (
        "technical_pass",
        "Pass technical review",
        "technical_review",
        "financial_review",
        ["reviewer", "mpie_planner"],
    ),
    (
        "financial_pass",
        "Pass financial review",
        "financial_review",
        "final_approval",
        ["financial_officer", "approver"],
    ),
    (
        "request_revision_tech",
        "Request revision (technical)",
        "technical_review",
        "revision_requested",
        ["reviewer", "mpie_planner"],
    ),
    (
        "request_revision_fin",
        "Request revision (financial)",
        "financial_review",
        "revision_requested",
        ["financial_officer", "approver"],
    ),
    (
        "resubmit",
        "Resubmit",
        "revision_requested",
        "submitted",
        ["sector_planner", "data_provider"],
    ),
    (
        "reject_submitted",
        "Reject",
        "submitted",
        "rejected",
        ["reviewer", "mpie_planner", "approver"],
    ),
    (
        "reject_technical",
        "Reject",
        "technical_review",
        "rejected",
        ["reviewer", "mpie_planner", "approver"],
    ),
    ("reject_financial", "Reject", "financial_review", "rejected", ["approver"]),
    ("final_approve", "Approve", "final_approval", "approved", ["approver"]),
    (
        "request_revision_final",
        "Request revision (final)",
        "final_approval",
        "revision_requested",
        ["approver"],
    ),
    ("reject_final", "Reject", "final_approval", "rejected", ["approver"]),
]

# Steps the author does; every other step needs a different person.
MAKER_STEPS = {"submit", "resubmit"}

# Decisions the author must be able to act on or understand.
COMMENT_TARGETS = {"revision_requested", "rejected"}


class Command(BaseCommand):
    help = "Seed the configurable project-proposal approval workflow (idempotent)."

    @transaction.atomic
    def handle(self, *args, **options):
        definition, created = WorkflowDefinition.objects.get_or_create(
            code="project-proposal-approval",
            defaults={
                "name": "Project Proposal Approval",
                "description": "Standard multi-level approval pipeline for project proposals.",
                "entity_type": "project_proposal",
                "is_active": True,
            },
        )

        if not created:
            # Administrators may have changed it; migrations bring later changes.
            self.stdout.write(f"Workflow '{definition.code}' exists: left as it is.")
            return

        states = {}
        for code, name, order, is_initial, is_final, is_approved in STATES:
            state, _ = WorkflowState.objects.get_or_create(
                definition=definition,
                code=code,
                defaults={
                    "name": name,
                    "order": order,
                    "is_initial": is_initial,
                    "is_final": is_final,
                    "is_approved": is_approved,
                },
            )
            states[code] = state

        for code, name, source, target, roles in TRANSITIONS:
            WorkflowTransition.objects.get_or_create(
                definition=definition,
                source_state=states[source],
                code=code,
                defaults={
                    "name": name,
                    "target_state": states[target],
                    "required_roles": roles,
                    "maker_allowed": code in MAKER_STEPS,
                    "comment_required": target in COMMENT_TARGETS,
                },
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"Workflow '{definition.code}' seeded: {len(STATES)} states, {len(TRANSITIONS)} transitions."
            )
        )
