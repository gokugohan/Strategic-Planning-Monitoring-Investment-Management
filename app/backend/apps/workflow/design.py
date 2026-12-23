"""Changing a workflow on the page (Spec §8.7 "Configurable engine", SRS CFG-003/004).

An administrator sends the whole workflow; it is checked as a whole and saved
only if it is sound. What can never be changed here, because the rest of the
system relies on it:

* the first status, the final ones, and which of them means "approved";
* the author's own steps (submit, resubmit): they tell who the maker is, so they
  can be renamed or lead elsewhere but not be removed, added or turned into
  review steps;
* a comment for revision requests and rejections;
* the Approver, and nobody else, for the final approval.
"""

from collections import defaultdict

from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils.text import slugify
from rest_framework import serializers
from rest_framework.exceptions import APIException, ValidationError

from .engine import FINAL_APPROVER
from .models import WorkflowDefinition, WorkflowInstance, WorkflowState, WorkflowTransition

# Whoever writes a record submits it; whoever reviews it does something else.
# National planners and administrators may do either, never for the same record.
AUTHOR_ROLES = ["sector_planner", "data_provider", "mpie_planner", "system_admin"]
REVIEW_ROLES = [
    "reviewer", "financial_officer", "me_officer", "approver", "mpie_planner", "system_admin",
]


class StateInput(serializers.Serializer):
    code = serializers.CharField(max_length=64)
    name = serializers.CharField(max_length=255)


class StepInput(serializers.Serializer):
    id = serializers.IntegerField(required=False, allow_null=True)
    name = serializers.CharField(max_length=255)
    source = serializers.CharField(max_length=64)
    target = serializers.CharField(max_length=64)
    required_roles = serializers.ListField(child=serializers.CharField(max_length=64))
    comment_required = serializers.BooleanField()


class DesignInput(serializers.Serializer):
    """Statuses in their order; ones the workflow does not have yet are added
    with the code given here, ones left out are removed. The same for steps."""

    version = serializers.CharField()
    states = StateInput(many=True)
    transitions = StepInput(many=True)
    reason = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")
    check_only = serializers.BooleanField(default=False)


class Conflict(APIException):
    status_code = 409
    default_detail = "Somebody else changed this workflow. Load it again."


def version_of(definition) -> str:
    return definition.updated_at.isoformat()


def _reach(start, edges) -> set:
    seen, todo = set(), [start]
    while todo:
        node = todo.pop()
        if node not in seen:
            seen.add(node)
            todo += edges[node]
    return seen


def find_problems(states: dict, steps: list, occupied: set, active_roles: set) -> list[dict]:
    """``states``: {code: {name, is_initial, is_final, is_approved}}; ``steps``:
    dicts as in StepInput with ``maker_allowed``; ``occupied``: codes of statuses
    that hold records now. Returns [{code, name}], translated by the page."""
    problems = []

    def add(code, name=""):
        problems.append({"code": code, "name": name})

    names = [s["name"].strip().lower() for s in states.values()]
    for name in sorted({n for n in names if names.count(n) > 1}):
        add("same_name", name)
    onward, back = defaultdict(set), defaultdict(set)
    pairs = set()
    for step in steps:
        source, target = states.get(step["source"]), states.get(step["target"])
        if source is None or target is None:
            add("unknown_status", step["name"])
            continue
        roles = set(step["required_roles"])
        if (step["source"], step["target"]) in pairs or step["source"] == step["target"]:
            add("same_step", step["name"])
        pairs.add((step["source"], step["target"]))
        onward[step["source"]].add(step["target"])
        back[step["target"]].add(step["source"])
        if source["is_final"]:
            add("after_final", step["name"])
        if not roles:
            add("no_role", step["name"])
        if step["maker_allowed"]:
            if target["is_final"]:
                add("author_decides", step["name"])
            if roles - set(AUTHOR_ROLES):
                add("author_role", step["name"])
        elif target["is_approved"]:
            if roles != {FINAL_APPROVER}:
                add("approver_only", step["name"])
        elif roles - set(REVIEW_ROLES):
            add("review_role", step["name"])
    authors_turn = {s["source"] for s in steps if s["maker_allowed"]}
    for step in steps:
        target = states.get(step["target"])
        explains = target and (
            step["target"] in authors_turn or (target["is_final"] and not target["is_approved"])
        )
        if explains and not step["maker_allowed"] and not step["comment_required"]:
            add("comment_needed", step["name"])

    initial = next((c for c, s in states.items() if s["is_initial"]), None)
    approved = [c for c, s in states.items() if s["is_approved"]]
    reached = _reach(initial, onward) if initial else set()
    leads_to_approval = set().union(*(_reach(c, back) for c in approved)) if approved else set()
    if not reached & set(approved):
        add("no_approval")
    for code, state in states.items():
        if code not in reached and code not in occupied:
            add("not_reached", state["name"])
        if not state["is_final"] and code not in leads_to_approval:
            add("dead_end", state["name"])
        if code in occupied and not state["is_final"]:
            able = {r for s in steps if s["source"] == code for r in s["required_roles"]}
            if not able & active_roles:
                add("nobody", state["name"])
    return problems


def _context(definition) -> tuple[set, set]:
    occupied = set(
        WorkflowInstance.objects.filter(definition=definition).values_list(
            "current_state__code", flat=True
        )
    )
    active_roles = set(
        get_user_model().objects.filter(is_active=True, roles__isnull=False)
        .values_list("roles__code", flat=True)
    )
    return occupied, active_roles


def _state_dict(state: WorkflowState) -> dict:
    return {
        "name": state.name, "is_initial": state.is_initial,
        "is_final": state.is_final, "is_approved": state.is_approved,
    }


def current_problems(definition) -> list[dict]:
    """The same check for the workflow as it is, e.g. one changed long ago."""
    states = {s.code: _state_dict(s) for s in definition.states.all()}
    by_pk = {s.pk: s.code for s in definition.states.all()}
    steps = [
        {
            "name": t.name, "source": by_pk.get(t.source_state_id),
            "target": by_pk.get(t.target_state_id), "required_roles": t.required_roles or [],
            "comment_required": t.comment_required, "maker_allowed": t.maker_allowed,
        }
        for t in definition.transitions.all()
    ]
    return find_problems(states, steps, *_context(definition))


def _new_code(name: str, taken: set) -> str:
    base = slugify(name).replace("-", "_")[:50] or "step"
    code, n = base, 2
    while code in taken:
        code, n = f"{base}_{n}", n + 1
    taken.add(code)
    return code


@transaction.atomic
def save_design(definition_id: int, data: dict) -> list[dict]:
    """Checks and saves. Returns the problems when only checking."""
    # Locked: no step can be taken, and no other change made, meanwhile (engine).
    definition = WorkflowDefinition.objects.select_for_update().get(pk=definition_id)
    if data["version"] != version_of(definition):
        raise Conflict()
    old_states = {s.code: s for s in definition.states.all()}
    old_steps = {t.pk: t for t in definition.transitions.select_related("source_state")}
    new_codes = [s["code"] for s in data["states"]]
    if len(set(new_codes)) != len(new_codes):
        raise ValidationError({"states": ["Each status can be listed once."]})
    ids = [t["id"] for t in data["transitions"] if t.get("id")]
    if len(set(ids)) != len(ids) or set(ids) - set(old_steps):
        raise ValidationError({"transitions": ["Unknown step."]})

    problems = []
    occupied, active_roles = _context(definition)
    states = {}
    for item in data["states"]:
        old = old_states.get(item["code"])
        plain = {"is_initial": False, "is_final": False, "is_approved": False}
        states[item["code"]] = (_state_dict(old) if old else plain) | {"name": item["name"]}
    for code in set(old_states) - set(new_codes):
        state = old_states[code]
        if state.is_initial or state.is_final:
            problems.append({"code": "fixed_status", "name": state.name})
        elif code in occupied:
            problems.append({"code": "in_use", "name": state.name})
    steps = []
    for item in data["transitions"]:
        old = old_steps.get(item.get("id"))
        steps.append(item | {"maker_allowed": bool(old and old.maker_allowed)})
        if old and old.maker_allowed and item["source"] != old.source_state.code:
            problems.append({"code": "author_step", "name": old.name})
    for pk in set(old_steps) - set(ids):
        if old_steps[pk].maker_allowed:
            problems.append({"code": "author_step", "name": old_steps[pk].name})
    problems += find_problems(states, steps, occupied - (set(old_states) - set(new_codes)), active_roles)
    if data["check_only"]:
        return problems
    if problems:
        raise ValidationError({"detail": "The workflow has problems.", "problems": problems})
    reason = data["reason"].strip()
    if not reason:
        raise ValidationError({"reason": ["A reason for this change is required."]})

    def store(record, **values):
        """Saves (and so audits) only what changes."""
        if set(record.required_roles if "required_roles" in values else ()) == set(
            values.get("required_roles", ())
        ):
            values.pop("required_roles", None)
        changed = [k for k, v in values.items() if getattr(record, k) != v]
        for key in changed:
            setattr(record, key, values[key])
        if changed or record.pk is None:
            record._change_reason = reason
            record.save()
        return record

    for pk in set(old_steps) - set(ids):
        old_steps[pk]._change_reason = reason
        old_steps[pk].delete()
    taken = set(WorkflowState.all_objects.filter(definition=definition).values_list("code", flat=True))
    saved = {}
    for order, item in enumerate(data["states"]):
        state = old_states.get(item["code"])
        if state is None:
            state = WorkflowState(definition=definition, code=_new_code(item["name"], taken))
        saved[item["code"]] = store(state, name=item["name"], order=order)
    codes = {t.code for t in old_steps.values()}
    for item in data["transitions"]:
        step = old_steps.get(item.get("id"))
        if step is None:
            step = WorkflowTransition(definition=definition, code=_new_code(item["name"], codes))
        store(
            step, name=item["name"], source_state_id=saved[item["source"]].pk,
            target_state_id=saved[item["target"]].pk,
            required_roles=sorted(set(item["required_roles"])),
            comment_required=item["comment_required"],
        )
    for code in set(old_states) - set(new_codes):
        old_states[code]._change_reason = reason
        old_states[code].delete()
    definition.save(update_fields=["updated_at"])  # a new version
    return []
