from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .forms import UserChangeForm, UserCreationForm
from .models import User
from .sessions import end_all_sessions


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    form = UserChangeForm
    add_form = UserCreationForm
    ordering = ["email"]
    list_display = ["email", "full_name", "ministry", "is_staff", "is_active"]
    list_filter = ["is_staff", "is_active", "roles"]
    search_fields = ["email", "full_name"]
    filter_horizontal = ["roles", "funding_sources", "groups", "user_permissions"]
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Profile", {"fields": ("full_name", "language", "ministry", "region", "funding_sources")}),
        (
            "Roles & permissions",
            {
                "fields": (
                    "roles",
                    "is_active",
                    "is_staff",
                    "is_superuser",
                    "groups",
                    "user_permissions",
                )
            },
        ),
        ("Important dates", {"fields": ("last_login",)}),
    )
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": ("email", "full_name", "password1", "password2"),
            },
        ),
    )

    def log_change(self, request, obj, message):
        """Called for every change, a new password included: whoever used the
        account until now signs in again."""
        end_all_sessions(obj)
        return super().log_change(request, obj, message)

    def has_delete_permission(self, request, obj=None):
        return False  # deactivate instead, as in the portal
