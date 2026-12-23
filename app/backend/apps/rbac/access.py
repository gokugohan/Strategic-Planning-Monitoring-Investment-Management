"""Default API permission. Kept apart from permissions.py (which defines a
viewset) so DRF can import it while loading its settings without a cycle."""

from rest_framework.permissions import BasePermission

from .matrix import has_internal_access


class HasInternalAccess(BasePermission):
    """Any internal role (everything except public_user)."""

    message = "Your account has no access to internal data."

    def has_permission(self, request, view):
        return has_internal_access(request.user)
