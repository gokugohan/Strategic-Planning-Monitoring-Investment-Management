from django.db import transaction
from rest_framework import viewsets
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import SAFE_METHODS, BasePermission, IsAuthenticated

from apps.common.models import SoftDeleteModel

from .access import HasInternalAccess  # noqa: F401  (re-export)
from .matrix import CREATE, DELETE, EDIT, MINISTRY, has_internal_access, write_rule
from .scoping import in_region, scope_queryset_to_user


class IsSystemAdmin(BasePermission):
    """Only the Super Administrator / System Admin (or a superuser)."""

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and (user.is_superuser or "system_admin" in user.role_codes)
        )


class HasAnyRole(BasePermission):
    """Grant access if the user holds any role listed in ``view.required_roles``.

    Superusers always pass. An empty/undefined ``required_roles`` means the
    permission is a no-op (authentication still required by DRF defaults).
    """

    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated:
            return False
        if user.is_superuser:
            return True
        required = set(getattr(view, "required_roles", set()) or set())
        if not required:
            return True
        return bool(set(user.role_codes) & required)


class MinistryScopedQuerysetMixin:
    """Restrict list/detail querysets to the user's ministry unless the user has
    a national-scope role (data-level RBAC, Unified Spec §7.2)."""

    ministry_scope_field = "ministry"

    def get_queryset(self):
        return scope_queryset_to_user(
            super().get_queryset(), self.request.user, self.ministry_scope_field
        )


def ministry_id_of(obj, path: str):
    """Follow a scope path such as "ministry" or "allocation__ministry"."""
    *parents, last = path.split("__")
    for name in parents:
        obj = getattr(obj, name, None)
        if obj is None:
            return None
    return getattr(obj, f"{last}_id", None)


def request_action(request, view) -> str | None:
    """Matrix action for this request; None for reads and for actions whose
    permission is decided elsewhere (e.g. workflow transitions)."""
    if request.method in SAFE_METHODS:
        return None
    if getattr(view, "action", None) in getattr(view, "delegated_actions", ()):
        return None
    if request.method == "DELETE":
        return DELETE
    if getattr(view, "action", None) == "create":
        return CREATE
    return EDIT


class RoleMatrixPermission(BasePermission):
    """Enforce apps.rbac.matrix for the view's ``matrix_resource``.

    Reads need internal access (any role except public_user); writes need a
    matching rule, and ministry-scoped rules only reach the user's own ministry.
    """

    message = "Your role does not allow this action."

    def has_permission(self, request, view):
        user = request.user
        if not has_internal_access(user):
            return False
        action = request_action(request, view)
        if action is None:
            return True
        return write_rule(user, view.matrix_resource, action) is not None

    def has_object_permission(self, request, view, obj):
        action = request_action(request, view)
        if action is None:
            return True
        user = request.user
        rule = write_rule(user, view.matrix_resource, action)
        if rule is None:
            return False
        if rule.scope == MINISTRY:
            if ministry_id_of(obj, view.ministry_scope_field) != user.ministry_id:
                return False
        if rule.own_only:
            owner_id = getattr(obj, f"{getattr(view, 'owner_field', 'created_by')}_id", None)
            if owner_id != user.pk:
                return False
        return user.limited_region is None or in_region(obj, user.limited_region)


def can_write_ministry(user, resource: str, action: str, ministry_id) -> bool:
    """Whether ``user`` may perform ``action`` on ``resource`` in that ministry."""
    rule = write_rule(user, resource, action)
    return rule is not None and (rule.scope != MINISTRY or ministry_id == user.ministry_id)


def assert_can_write_ministry(user, resource: str, action: str, ministry_id) -> None:
    """Raise unless ``user`` may perform ``action`` on ``resource`` in that ministry."""
    rule = write_rule(user, resource, action)
    if rule is None:
        raise PermissionDenied("Your role does not allow this action.")
    if rule.scope == MINISTRY and ministry_id != user.ministry_id:
        raise PermissionDenied("You can only manage data of your own ministry.")


def assert_readable_references(user, serializer) -> None:
    """Refuse a link to a record of another ministry that the user cannot read.

    It gets the same answer as a number that does not exist. A link that is
    already on the record may stay.
    """
    from apps.planning.access import goals_visible_to
    from apps.planning.models import StrategicGoal

    for field, record in serializer.validated_data.items():
        model = type(record)
        if (
            not isinstance(record, SoftDeleteModel)
            or not any(f.name == "ministry" for f in model._meta.fields)
            or getattr(serializer.instance, field, None) == record
        ):
            continue
        readable = (
            goals_visible_to(user)
            if model is StrategicGoal
            else scope_queryset_to_user(model.objects.all(), user)
        )
        if not readable.filter(pk=record.pk).exists():
            raise ValidationError(
                {field: [f'Invalid pk "{record.pk}" - object does not exist.']}
            )


def assert_in_region(user, serializer) -> None:
    """An account limited to a municipality writes only there. Without a place
    a proposal gets that municipality; another one is refused, not changed."""
    region = user.limited_region
    if region is None:
        return
    data, instance = serializer.validated_data, serializer.instance
    model = serializer.Meta.model
    fields = {f.name for f in model._meta.fields}
    if "municipality" in fields and data.get("municipality") is None and (
        instance is None or "municipality" in data
    ):
        data["municipality"] = region
    links = {name: value for name, value in data.items() if name in fields}
    if instance is not None:
        links = {f: getattr(instance, f) for f in fields if f not in links} | links
    if not in_region(model(**links), region):
        raise PermissionDenied("Your account can only change data of its own municipality.")


class ScopedModelViewSet(MinistryScopedQuerysetMixin, viewsets.ModelViewSet):
    """ModelViewSet with ministry read-scoping and the role write matrix.

    Subclasses set ``matrix_resource`` and, if the ministry is reached through
    a relation, ``ministry_scope_field`` (e.g. "indicator__ministry"). Saves go
    through ``scoped_save`` which decides the record's ministry:

    * ministry-scoped writers always write into their own ministry; asking for
      another ministry is refused (403), never silently changed;
    * national writers choose the ministry (default: their own, if any).
    """

    permission_classes = [IsAuthenticated, RoleMatrixPermission]
    matrix_resource: str = ""
    delegated_actions: tuple = ()

    # A save and everything that belongs to it succeed or fail together.
    @transaction.atomic
    def create(self, request, *args, **kwargs):
        return super().create(request, *args, **kwargs)

    @transaction.atomic
    def update(self, request, *args, **kwargs):
        return super().update(request, *args, **kwargs)

    @transaction.atomic
    def destroy(self, request, *args, **kwargs):
        return super().destroy(request, *args, **kwargs)

    def perform_create(self, serializer):
        self.scoped_save(serializer)

    def perform_update(self, serializer):
        self.scoped_save(serializer)

    def scoped_save(self, serializer, **extra):
        user = self.request.user
        instance = serializer.instance
        action = CREATE if instance is None else EDIT
        field = self.ministry_scope_field

        if field == "ministry":
            requested = serializer.validated_data.get("ministry")
            if requested is not None:
                ministry = requested
            elif instance is not None:
                ministry = instance.ministry
            else:
                ministry = user.ministry
            if ministry is None:
                raise ValidationError({"ministry": ["Choose the ministry this record belongs to."]})
            assert_can_write_ministry(user, self.matrix_resource, action, ministry.pk)
            extra["ministry"] = ministry
        else:
            parent_name, rest = field.split("__", 1)
            parent = serializer.validated_data.get(parent_name) or getattr(instance, parent_name, None)
            assert_can_write_ministry(
                user, self.matrix_resource, action, ministry_id_of(parent, rest) if parent else None
            )
        assert_readable_references(user, serializer)
        assert_in_region(user, serializer)
        return serializer.save(**extra)
