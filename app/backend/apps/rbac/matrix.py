"""Role -> write-permission matrix.

WRITE_RULES holds the defaults. System administrators can change a cell on the
Roles & permissions page (role_permissions.py); changes are stored as
RolePermission rows and win over the default. LOCKED_ROLES always keep theirs.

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
    # Approving or returning indicator values that others entered
    "indicator_review": {
        "system_admin": Rule("E", NATIONAL),
        "mpie_planner": Rule("E", NATIONAL),
        "reviewer": Rule("E", MINISTRY),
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
    # Putting approved projects on the public pages
    "publication": {
        "system_admin": Rule("E", NATIONAL),
        "mpie_planner": Rule("E", NATIONAL),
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

ACTIONS = CREATE + EDIT + DELETE

# Never editable: administrators cannot lock themselves out, and oversight and
# external roles stay read-only by definition.
LOCKED_ROLES = {"system_admin", "auditor", "donor_viewer", "public_user"}

# The national framework, and decisions taken for the whole country.
NATIONAL_ONLY = {"budget_config", "reporting_period", "publication"}

# Resources whose endpoints know who created a record.
OWN_ONLY_RESOURCES = {"proposal"}

# Resources with a single thing to allow.
EDIT_ONLY = {"indicator_review", "publication"}

# Tied to a place, so accounts limited to one municipality can write them.
# Plans, indicator definitions, periods and ceilings are not (scoping.py).
LOCAL_RESOURCES = {
    "proposal",
    "project_monitoring",
    "budget_entry",
    "indicator_value",
    "indicator_review",
    "document",
}

# Maker-checker: whoever reviews or approves these cannot also write them.
CHECKER_ROLES = {"reviewer", "approver"}
CHECKED_RESOURCES = {"proposal", "indicator_value"}
MAKER_ONLY = {("data_provider", "indicator_review")}


def load_overrides(role_codes=None) -> dict[tuple[str, str], Rule]:
    """Stored changes as {(role, resource): Rule}, for these roles or all."""
    from .models import RolePermission

    qs = RolePermission.objects.exclude(role__code__in=LOCKED_ROLES)
    if role_codes is not None:
        qs = qs.filter(role__code__in=role_codes)
    return {
        (role, resource): Rule(actions, scope, own_only)
        for role, resource, actions, scope, own_only in qs.values_list(
            "role__code", "resource", "actions", "scope", "own_only"
        )
    }


def role_rule(role: str, resource: str, overrides: dict) -> Rule | None:
    """The rule in force for one role, or None if it may not write."""
    rule = overrides.get((role, resource)) or WRITE_RULES[resource].get(role)
    return rule if rule and rule.actions else None


def rules_in_force(resource: str) -> dict[str, Rule]:
    """{role: rule} of every role that may write ``resource``."""
    overrides = load_overrides()
    roles = set(WRITE_RULES[resource]) | {role for role, res in overrides if res == resource}
    found = {role: role_rule(role, resource, overrides) for role in roles}
    return {role: rule for role, rule in found.items() if rule}


# Roles that may read internal data. public_user only gets the public portal.
EXTERNAL_ONLY_ROLES = {"public_user"}


def has_internal_access(user) -> bool:
    if not getattr(user, "is_authenticated", False):
        return False
    if user.is_superuser:
        return True
    return bool(set(user.role_codes) - EXTERNAL_ONLY_ROLES)


def permissions_for(user) -> dict:
    """Per-resource write permissions for the UI (the rules in force).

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
    if user.limited_region and resource not in LOCAL_RESOURCES:
        return None
    overrides = user.permission_overrides
    rules = (role_rule(role, resource, overrides) for role in user.role_codes)
    granted = [rule for rule in rules if rule and action in rule.actions]
    if not granted:
        return None
    # national beats ministry; unrestricted beats own-only
    return min(granted, key=lambda r: (r.scope != NATIONAL, r.own_only))
