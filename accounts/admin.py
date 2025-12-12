# =========================
# accounts/admin.py
# =========================
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin
from django.utils.html import format_html

from .models import User


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    ordering = ("id",)
    list_display = (
        "id",
        "username",
        "display_name",
        "gender",
        "avatar_preview",
        "is_staff",
        "is_active",
        "date_joined",
    )
    list_filter = ("gender", "is_staff", "is_active", "date_joined")
    search_fields = ("username", "display_name", "email")
    readonly_fields = ("avatar_preview_large", "last_login", "date_joined")

    fieldsets = (
        (None, {"fields": ("username", "password")}),
        ("Profile", {"fields": ("display_name", "gender", "avatar", "avatar_preview_large")}),
        ("Personal info", {"fields": ("first_name", "last_name", "email")}),
        (
            "Permissions",
            {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")},
        ),
        ("Important dates", {"fields": ("last_login", "date_joined")}),
    )

    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": ("username", "display_name", "gender", "password1", "password2"),
            },
        ),
    )

    def avatar_preview(self, obj):
        if not obj.avatar:
            return "-"
        return format_html(
            '<img src="{}" style="width:36px;height:36px;border-radius:999px;object-fit:cover;border:1px solid #ddd;" />',
            obj.avatar.url,
        )
    avatar_preview.short_description = "Avatar"

    def avatar_preview_large(self, obj):
        if not obj.avatar:
            return "-"
        return format_html(
            '<img src="{}" style="width:140px;height:140px;border-radius:18px;object-fit:cover;border:1px solid #ddd;" />',
            obj.avatar.url,
        )
    avatar_preview_large.short_description = "Avatar Preview"
