from django.utils.translation import gettext_lazy as _
from django.contrib import admin

from .models import Category, Project, Task

admin.site.site_header = _("TaskFlow · администрирование")


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = ("title", "status", "priority", "project", "owner", "created_at")
    list_filter = ("status", "priority", "category")
    search_fields = ("title", "description")


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ("name", "owner", "created_at")
    search_fields = ("name",)


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "color")
    search_fields = ("name",)
