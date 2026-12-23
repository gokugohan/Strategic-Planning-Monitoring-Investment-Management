"""Role -> write-permission matrix (single source of truth).

Reading follows data scope (national-scope roles read every ministry, others
only their own). WRITING is granted only by this table: national read scope
never implies write access. A user holding several roles gets the union.

Actions: C = create, E = edit, D = delete (soft delete, recoverable).
Scope:   NATIONAL = any ministry, MINISTRY = the user's own ministry only.
own_only: the user may edit/delete only records they created.

Reviewers and approvers act through workflow transitions, whose own
required_roles are checked by the workflow engine, not through this table.
The public_user role has no access to the internal API at all.
"""

from dataclasses import dataclass

NATIONAL = "national"
MINISTRY = "ministry"

CREATE, EDIT, DELETE = "C", "E", "D"


@dataclass(frozen=True)
class Rule:
    actions: str
    scope: str
    own_only: bool = False


_ADMINS = {
    "system_admin": Rule("CED", NATIONAL),
    "mpie_planner": Rule("CED", NATIONAL),
}

WRITE_RULES: dict[str, dict[str, Rule]] = {
    # Strategic goals, outcomes, objectives
    "planning": {**_ADMINS, "sector_planner": Rule("CE", MINISTRY)},
    "program": {**_ADMINS, "sector_planner": Rule("CE", MINISTRY)},
    # Milestones and progress updates of goals, kept by the line ministry
    "goal_monitoring": {
        **_ADMINS,
        "sector_planner": Rule("CED", MINISTRY),
        "me_officer": Rule("CE", MINISTRY),
    },
    # Indicator definitions (baseline, target, formula, disaggregation)
    "indicator": {**_ADMINS, "me_officer": Rule("CE", MINISTRY)},
    # Indicator values (data entry, import, offline sync)
    "indicator_value": {
        **_ADMINS,
        "data_provider": Rule("CED", MINISTRY),
        "me_officer": Rule("CED", MINISTRY),
    },
    # Reporting periods: due dates, checks per ministry, lock and edit grants
    "reporting_period": {**_ADMINS},
    "proposal": {
        **_ADMINS,
        "sector_planner": Rule("CE", MINISTRY),
        "data_provider": Rule("CE", MINISTRY, own_only=True),
    },
    # Implementation of approved projects: dates, milestones, progress reports
    "project_monitoring": {
        **_ADMINS,
        "sector_planner": Rule("CED", MINISTRY),
        "me_officer": Rule("CE", MINISTRY),
        "data_provider": Rule("C", MINISTRY),  # field reports
    },
    # Budget ceilings and funding sources (national budget framework)
    "budget_config": {**_ADMINS},
    # Budget allocations and expenditures
    "budget_entry": {**_ADMINS, "financial_officer": Rule("CED", MINISTRY)},
    "document": {
        **_ADMINS,
        "sector_planner": Rule("CED", MINISTRY),
        "data_provider": Rule("CED", MINISTRY),
        "me_officer": Rule("CED", MINISTRY),
        "financial_officer": Rule("CED", MINISTRY),
        "reviewer": Rule("C", MINISTRY),
    },
}

# Roles that may read internal data. public_user only gets the public portal.
EXTERNAL_ONLY_ROLES = {"public_user"}


def has_internal_access(user) -> bool:
    if not getattr(user, "is_authenticated", False):
        return False
    if user.is_superuser:
        return True
    return bool(set(user.role_codes) - EXTERNAL_ONLY_ROLES)


def permissions_for(user) -> dict:
    """Per-resource write permissions for the UI (computed from WRITE_RULES).

    {"planning": {"create": "national"|"ministry"|None, "edit": ..., "delete": ...,
                  "own_only": bool}, ...}
    The server enforces these regardless; the UI uses them to hide actions.
    """
    out = {}
    for resource in WRITE_RULES:
        entry = {"own_only": False}
        for action, key in ((CREATE, "create"), (EDIT, "edit"), (DELETE, "delete")):
            rule = write_rule(user, resource, action)
            entry[key] = rule.scope if rule else None
            if rule and rule.own_only and key == "edit":
                entry["own_only"] = True
        out[resource] = entry
    return out


def write_rule(user, resource: str, action: str) -> Rule | None:
    """Most permissive rule granting ``action`` on ``resource``, or None."""
    if not getattr(user, "is_authenticated", False):
        return None
    if user.is_superuser:
        return Rule("CED", NATIONAL)
    rules = WRITE_RULES[resource]
    granted = [rules[r] for r in user.role_codes if r in rules and action in rules[r].actions]
    if not granted:
        return None
    # national beats ministry; unrestricted beats own-only
    return min(granted, key=lambda r: (r.scope != NATIONAL, r.own_only))
