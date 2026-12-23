"""Roles & permissions page: read and change what each role may write.

  GET /api/portal/role-permissions/          every role with its rules
  PUT /api/portal/role-permissions/<code>/   change some of one role's rules

A change applies from the user's next request. Only differences from the
defaults in matrix.py are stored, and each save is one audit log entry.
"""

from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.models import AuditLog
from apps.common.signals import _write_log

from .matrix import (
    ACTIONS,
    CHECKED_RESOURCES,
    CHECKER_ROLES,
    EDIT_ONLY,
    LOCKED_ROLES,
    MAKER_ONLY,
    MINISTRY,
    NATIONAL,
    NATIONAL_ONLY,
    OWN_ONLY_RESOURCES,
    WRITE_RULES,
    Rule,
    load_overrides,
    role_rule,
)
from .models import Role, RolePermission
from .permissions import IsSystemAdmin

ACTION_NAMES = {"C": "create", "E": "edit", "D": "delete"}


def blocked_reason(role: Role, resource: str) -> str:
    """Why this role can never write ``resource`` ("" if it can)."""
    if role.code in CHECKER_ROLES and resource in CHECKED_RESOURCES:
        return "This role reviews or approves these records, so it cannot also write them."
    if (role.code, resource) in MAKER_ONLY:
        return "This role enters these records, so it cannot also approve them."
    if resource in NATIONAL_ONLY and not role.national_scope:
        return "Only roles that work across all ministries can manage this."
    return ""


def allowed_scopes(role: Role, resource: str) -> list[str]:
    if resource in NATIONAL_ONLY:
        return [NATIONAL]
    # Writing where one cannot read makes no sense.
    return [MINISTRY, NATIONAL] if role.national_scope else [MINISTRY]


def describe(rule: Rule | None) -> str:
    """For the audit log, e.g. "create, edit (own ministry)"."""
    if rule is None:
        return "read only"
    where = "all ministries" if rule.scope == NATIONAL else "own ministry"
    own = ", own records only" if rule.own_only else ""
    return f"{', '.join(ACTION_NAMES[a] for a in rule.actions)} ({where}{own})"


class RolePermissionInput(serializers.Serializer):
    actions = serializers.CharField(allow_blank=True, max_length=3)
    scope = serializers.ChoiceField([MINISTRY, NATIONAL])
    own_only = serializers.BooleanField(default=False)

    def validate_actions(self, value):
        if set(value) - set(ACTIONS) or len(set(value)) != len(value):
            raise serializers.ValidationError("Use C, E and D, each at most once.")
        return "".join(a for a in ACTIONS if a in value)


class RolePermissionsInput(serializers.Serializer):
    rules = serializers.DictField(child=RolePermissionInput(), allow_empty=False)
    reason = serializers.CharField(max_length=500)

    def validate_rules(self, rules):
        role, errors = self.context["role"], {}
        for resource, rule in rules.items():
            if resource not in WRITE_RULES:
                errors[resource] = "Unknown kind of data."
            elif not rule["actions"]:
                continue
            elif blocked_reason(role, resource):
                errors[resource] = blocked_reason(role, resource)
            elif rule["scope"] not in allowed_scopes(role, resource):
                errors[resource] = "This role cannot be given that reach."
            elif resource in EDIT_ONLY and rule["actions"] != "E":
                errors[resource] = "Only Edit can be allowed here."
            elif rule["own_only"] and resource not in OWN_ONLY_RESOURCES:
                errors[resource] = "Limiting to own records is not available here."
        if errors:
            raise serializers.ValidationError(errors)
        return rules


def role_payload(role: Role, overrides: dict) -> dict:
    def as_dict(rule, scopes):
        if rule is None:
            return {"actions": "", "scope": scopes[0], "own_only": False}
        return {"actions": rule.actions, "scope": rule.scope, "own_only": rule.own_only}

    rules = {}
    for resource in WRITE_RULES:
        scopes = allowed_scopes(role, resource)
        rules[resource] = {
            **as_dict(role_rule(role.code, resource, overrides), scopes),
            "default": as_dict(role_rule(role.code, resource, {}), scopes),
            "scopes": scopes,
            "blocked": blocked_reason(role, resource),
            "edit_only": resource in EDIT_ONLY,
        }
    return {
        "code": role.code,
        "name": role.name,
        "description": role.description,
        "national_scope": role.national_scope,
        "locked": role.code in LOCKED_ROLES,
        "user_count": role.user_count,
        "rules": rules,
    }


def _roles():
    return Role.objects.annotate(
        user_count=Count("users", filter=Q(users__is_active=True), distinct=True)
    )


class RolePermissionsView(APIView):
    permission_classes = [IsSystemAdmin]

    @extend_schema(responses={200: dict}, operation_id="role_permissions_list")
    def get(self, request):
        overrides = load_overrides()
        return Response({
            "own_only_resources": sorted(OWN_ONLY_RESOURCES),
            "roles": [role_payload(role, overrides) for role in _roles()],
        })


class RolePermissionView(APIView):
    permission_classes = [IsSystemAdmin]

    @extend_schema(request=RolePermissionsInput, responses={200: dict})
    def put(self, request, code):
        with transaction.atomic():
            # Locked, so two administrators saving at once are applied in turn.
            role = get_object_or_404(Role.objects.select_for_update(), code=code)
            if role.code in LOCKED_ROLES:
                raise serializers.ValidationError({"detail": "The permissions of this role are fixed."})
            data = RolePermissionsInput(data=request.data, context={"role": role})
            data.is_valid(raise_exception=True)
            before, changes = load_overrides([role.code]), {}
            for resource, values in data.validated_data["rules"].items():
                old = role_rule(role.code, resource, before)
                new = Rule(values["actions"], values["scope"], values["own_only"]) if values["actions"] else None
                if new == old:
                    continue
                changes[resource] = {"from": describe(old), "to": describe(new)}
                if new == role_rule(role.code, resource, {}):
                    RolePermission.objects.filter(role=role, resource=resource).delete()
                else:
                    RolePermission.objects.update_or_create(
                        role=role, resource=resource, defaults={**values, "updated_by": request.user}
                    )
            if changes:
                role._change_reason = data.validated_data["reason"]
                _write_log(AuditLog.Action.UPDATE, role, changes)
        return Response(role_payload(_roles().get(pk=role.pk), load_overrides([role.code])))
