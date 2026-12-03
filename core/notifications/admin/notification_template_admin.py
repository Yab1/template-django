from django.contrib import admin
from django.utils.translation import gettext_lazy as _

from core.notifications.models import NotificationTemplate


@admin.register(NotificationTemplate)
class NotificationTemplateAdmin(admin.ModelAdmin):
    """Admin interface for NotificationTemplate model."""

    list_display = ("event_code", "channel", "locale", "version", "is_active", "category", "created_at")
    list_filter = ("channel", "category", "locale", "is_active", "created_at")
    search_fields = ("id", "reference_id", "event_code", "subject", "body")
    readonly_fields = ("id", "version", "created_at", "updated_at")
    ordering = ("event_code", "channel", "locale", "-version")
    show_in_index = True
    fieldsets = (
        (
            _("Basic Information"),
            {"fields": ("id", "reference_id", "event_code", "channel", "category", "locale", "version")},
        ),
        (_("Content"), {"fields": ("subject", "body", "format", "is_active")}),
        (_("Visibility"), {"fields": ("is_visible", "deleted_at", "deleted_by")}),
        (_("Metadata"), {"fields": ("created_at", "updated_at", "metadata"), "classes": ("collapse",)}),
    )
