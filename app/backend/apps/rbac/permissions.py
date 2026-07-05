from rest_framework import viewsets
from rest_framework.permissions import BasePermission

# Roles that can act on any proposal regardless of authorship.
_ELEVATED_ROLES = {"system_admin", "mpie_planner", "approver", "reviewer", "financial_officer"}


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


class IsOwnerOrElevated(BasePermission):
    """Object-level permission: allow safe (read) methods for everyone, but
    restrict unsafe methods (PUT, PATCH, DELETE) to:

    * the object's author/owner (``created_by`` FK), OR
    * a user holding an elevated role or national-scope flag.

    The ``owner_field`` class attribute on the view (default ``"created_by"``)
    controls which FK is checked.
    """

    def has_object_permission(self, request, view, obj):
        from rest_framework.permissions import SAFE_METHODS

        if request.method in SAFE_METHODS:
            return True
        user = request.user
        if not user or not user.is_authenticated:
            return False
        if user.is_superuser or user.has_national_scope:
            return True
        if user.role_codes & _ELEVATED_ROLES:
            return True
        owner_field = getattr(view, "owner_field", "created_by")
        owner_id = getattr(obj, f"{owner_field}_id", None)
        return owner_id is not None and owner_id == user.pk


def scope_queryset_to_user(qs, user, ministry_field="ministry"):
    """Restrict ``qs`` to the user's ministry unless they hold a national-scope
    role (data-level RBAC, Unified Spec §7.2). Reusable outside viewsets."""
    if not getattr(user, "is_authenticated", False):
        return qs.none()
    if user.has_national_scope:
        return qs
    if user.ministry_id:
        return qs.filter(**{f"{ministry_field}_id": user.ministry_id})
    return qs.none()


class MinistryScopedQuerysetMixin:
    """Restrict list/detail querysets to the user's ministry unless the user has
    a national-scope role (data-level RBAC, Unified Spec §7.2)."""

    ministry_scope_field = "ministry"

    def get_queryset(self):
        return scope_queryset_to_user(
            super().get_queryset(), self.request.user, self.ministry_scope_field
        )


class ScopedModelViewSet(MinistryScopedQuerysetMixin, viewsets.ModelViewSet):
    """ModelViewSet with ministry data-scoping baked in."""

    pass
