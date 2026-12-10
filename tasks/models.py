from django.utils.translation import gettext_lazy as _
from django.conf import settings
from django.core.validators import MinLengthValidator
from django.db import models


class Project(models.Model):
    name = models.CharField(_("название"), max_length=100, validators=[MinLengthValidator(3)])
    description = models.TextField(_("описание"), blank=True, max_length=1000)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("name", "pk")

    def __str__(self):
        return self.name


class Category(models.Model):
    class Color(models.TextChoices):
        PURPLE = "purple", _("Фиолетовый")
        BLUE = "blue", _("Синий")
        GREEN = "green", _("Зелёный")
        AMBER = "amber", _("Янтарный")

    name = models.CharField(_("название"), max_length=60, unique=True, validators=[MinLengthValidator(2)])
    color = models.CharField(max_length=10, choices=Color.choices, default=Color.PURPLE)

    class Meta:
        ordering = ("name", "pk")

    def __str__(self):
        return self.name


class Task(models.Model):
    class Status(models.TextChoices):
        TODO = "todo", _("К выполнению")
        IN_PROGRESS = "in_progress", _("В работе")
        DONE = "done", _("Готово")

    class Priority(models.TextChoices):
        LOW = "low", _("Низкий")
        MEDIUM = "medium", _("Средний")
        HIGH = "high", _("Высокий")

    project = models.ForeignKey(Project, on_delete=models.RESTRICT, related_name="tasks")
    category = models.ForeignKey(
        Category, on_delete=models.SET_NULL, null=True, blank=True, related_name="tasks",
    )
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    assignee = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="assigned_tasks",
    )
    title = models.CharField(_("название"), max_length=120, validators=[MinLengthValidator(3)])
    description = models.TextField(_("описание"), blank=True, max_length=1000)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.TODO)
    priority = models.CharField(max_length=10, choices=Priority.choices, default=Priority.MEDIUM)
    due_date = models.DateField(_("срок"), null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at", "-pk")

    def __str__(self):
        return self.title


class ProjectInvitation(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Ожидает ответа"
        ACCEPTED = "accepted", "Принято"
        DECLINED = "declined", "Отклонено"

    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="invitations")
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="project_invitations",
    )
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at", "-pk")
        constraints = [
            models.UniqueConstraint(fields=("project", "recipient"), name="unique_project_invitation"),
        ]


class ChecklistItem(models.Model):
    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name="checklist")
    title = models.CharField(max_length=150)
    completed = models.BooleanField(default=False)

    class Meta:
        ordering = ("pk",)


class Comment(models.Model):
    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name="comments")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    body = models.TextField(max_length=2000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("created_at", "pk")
