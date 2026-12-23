"""Ministerial final approval after the financial review (Spec §8.7).

Until now passing the financial review approved a proposal, and a financial
officer could do that alone. The standard workflow gets a separate last step for
the Approver. Proposals in financial review stay there and continue with it;
decisions already taken, and their history, are left as they are.
"""

from django.db import migrations

APPROVER = "approver"


def add_final_step(definition, State, Transition) -> str:
    """"added", "not needed" or "customised" (left alone, to be checked)."""
    transitions = Transition.objects.filter(definition=definition)
    approving = list(
        transitions.filter(target_state__is_approved=True).select_related(
            "source_state", "target_state"
        )
    )
    if approving and all(t.required_roles == [APPROVER] for t in approving):
        return "not needed"
    states = {s.code: s for s in State.objects.filter(definition=definition, is_deleted=False)}
    standard = (
        len(approving) == 1
        and approving[0].code == "financial_pass"
        and approving[0].source_state.code == "financial_review"
        and "final_approval" not in states
        and {"revision_requested", "rejected"} <= set(states)
        and all(states[code].is_final is (code == "rejected") for code in ("revision_requested", "rejected"))
        and not states["rejected"].is_approved
    )
    if not standard:
        return "customised"

    financial_pass, approved = approving[0], approving[0].target_state
    order = financial_pass.source_state.order + 1
    for state in states.values():
        if state.order >= order:
            state.order += 1
            state.save(update_fields=["order"])
    final = State.objects.create(
        definition=definition, code="final_approval", name="Final Approval", order=order
    )
    financial_pass.target_state = final
    financial_pass.save(update_fields=["target_state"])
    for code, name, target, comment in (
        ("final_approve", "Approve", approved, False),
        ("request_revision_final", "Request revision (final)", states["revision_requested"], True),
        ("reject_final", "Reject", states["rejected"], True),
    ):
        Transition.objects.create(
            definition=definition, code=code, name=name, source_state=final, target_state=target,
            required_roles=[APPROVER], maker_allowed=False, comment_required=comment,
        )
    return "added"


def forwards(apps, schema_editor):
    Definition = apps.get_model("workflow", "WorkflowDefinition")
    State = apps.get_model("workflow", "WorkflowState")
    Transition = apps.get_model("workflow", "WorkflowTransition")
    for definition in Definition.objects.filter(entity_type="project_proposal", is_deleted=False):
        if add_final_step(definition, State, Transition) == "customised":
            print(
                f"\n  NOTE: the workflow '{definition.code}' was changed by an administrator and was "
                "left as it is. Only an Approver can approve proposals from now on: check under "
                "Administration > Workflows that a step for the Approver leads to the approved status."
            )


class Migration(migrations.Migration):
    dependencies = [
        ("workflow", "0004_workflowtransition_comment_required"),
        ("common", "0005_audit_log_read_only"),
    ]

    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
