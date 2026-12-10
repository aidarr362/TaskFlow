from collections.abc import Mapping

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.db.models.deletion import RestrictedError
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from rest_framework import generics, permissions, serializers, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import exception_handler

from .access import is_manager, is_project_member, manages_project, manages_task
from .models import Category, Project, Task

User = get_user_model()


def json_errors(exc, context):
    response = exception_handler(exc, context)
    if response is not None and isinstance(exc, serializers.ValidationError):
        response.data = {"errors": response.data}
    return response


class AccountSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("id", "username", "email")


class RegistrationSerializer(AccountSerializer):
    email = serializers.EmailField(required=True)
    password = serializers.CharField(write_only=True, trim_whitespace=False, max_length=128)

    class Meta(AccountSerializer.Meta):
        fields = (*AccountSerializer.Meta.fields, "password")

    def validate(self, attrs):
        try:
            validate_password(attrs["password"], User(username=attrs["username"], email=attrs["email"]))
        except DjangoValidationError as error:
            raise serializers.ValidationError({"password": error.messages}) from error
        return attrs

    def create(self, validated_data):
        try:
            with transaction.atomic():
                return User.objects.create_user(**validated_data)
        except IntegrityError as error:
            if not User.objects.filter(username=validated_data["username"]).exists():
                raise
            raise serializers.ValidationError({"username": _("Это имя уже занято.")}) from error


class Registration(generics.CreateAPIView):
    serializer_class = RegistrationSerializer
    permission_classes = [permissions.AllowAny]


class Profile(generics.RetrieveAPIView):
    serializer_class = AccountSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        return self.request.user


class ProjectSerializer(serializers.ModelSerializer):
    owner_name = serializers.CharField(source="owner.username", read_only=True)

    class Meta:
        model = Project
        fields = ("id", "name", "description", "owner", "owner_name", "created_at")
        read_only_fields = ("owner",)


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ("id", "name", "color")


class TaskSerializer(serializers.ModelSerializer):
    assignee_name = serializers.CharField(source="assignee.username", read_only=True, default=None)
    project_name = serializers.CharField(source="project.name", read_only=True)
    category_detail = CategorySerializer(source="category", read_only=True)
    owner_name = serializers.CharField(source="owner.username", read_only=True)

    class Meta:
        model = Task
        fields = (
            "id", "title", "description", "status", "priority", "due_date", "created_at",
            "project", "project_name", "category", "category_detail", "owner", "owner_name",
            "assignee", "assignee_name",
        )
        read_only_fields = ("owner",)

    def validate(self, attrs):
        user = self.context["request"].user
        previous_project = self.instance.project if self.instance else None
        project = attrs.get("project", previous_project)
        if project and project != previous_project and (
            not is_project_member(user.pk, project) and not is_manager(user)
        ):
            raise serializers.ValidationError({"project": _("Выберите свой проект или примите приглашение.")})
        assignee = attrs.get("assignee", self.instance.assignee if self.instance else None)
        if "assignee" in attrs:
            changing_assignment = assignee != (self.instance.assignee if self.instance else None)
            if changing_assignment and project and not manages_project(user, project):
                # A member may clear an old assignment when moving their own task.
                if assignee is not None or project == previous_project:
                    raise serializers.ValidationError({"assignee": _("Назначать исполнителя может владелец проекта.")})
        if assignee and project and (project != previous_project or "assignee" in attrs):
            if not is_project_member(assignee.pk, project):
                raise serializers.ValidationError({"assignee": _("Выберите участника этого проекта.")})
        due_date = attrs.get("due_date")
        if due_date and due_date < timezone.localdate() and (
            self.instance is None or due_date != self.instance.due_date
        ):
            raise serializers.ValidationError({"due_date": _("Срок не может быть в прошлом.")})
        return attrs


class OwnerOrManager(permissions.BasePermission):
    message = _("Изменять запись может её владелец или администратор.")

    def has_object_permission(self, request, view, obj):
        return (
            request.method in permissions.SAFE_METHODS
            or obj.owner_id == request.user.pk
            or is_manager(request.user)
        )


class CategoryAccess(permissions.BasePermission):
    message = _("Категориями управляет администратор.")

    def has_permission(self, request, view):
        return request.method in permissions.SAFE_METHODS or is_manager(request.user)


class OwnedViewSet(viewsets.ModelViewSet):
    permission_classes = [permissions.IsAuthenticatedOrReadOnly, OwnerOrManager]

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)


class ProjectViewSet(OwnedViewSet):
    queryset = Project.objects.select_related("owner")
    serializer_class = ProjectSerializer

    def perform_destroy(self, instance):
        try:
            instance.delete()
        except RestrictedError as error:
            raise serializers.ValidationError({
                "project": _("Сначала перенесите или удалите задачи этого проекта."),
            }) from error


class CategoryViewSet(viewsets.ModelViewSet):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    permission_classes = [permissions.IsAuthenticatedOrReadOnly, CategoryAccess]


class TaskAccess(OwnerOrManager):
    message = _("У вас нет прав на это действие с задачей.")

    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS or manages_task(request.user, obj):
            return True
        return (
            request.method == "PATCH"
            and obj.assignee_id == request.user.pk
            and isinstance(request.data, Mapping)
            and set(request.data) == {"status"}
        )


class TaskViewSet(OwnedViewSet):
    permission_classes = [permissions.IsAuthenticatedOrReadOnly, TaskAccess]
    queryset = Task.objects.select_related("project", "category", "owner", "assignee")
    serializer_class = TaskSerializer
    filterset_fields = ("status", "priority", "project", "category", "assignee")
    search_fields = ("title", "description")
    ordering_fields = ("created_at", "title", "due_date")
    ordering = ("-created_at", "-pk")

    def get_queryset(self):
        queryset = super().get_queryset()
        if self.action in ("update", "partial_update", "destroy"):
            return queryset.select_for_update(of=("self",))
        return queryset

    @transaction.atomic
    def update(self, request, *args, **kwargs):
        return super().update(request, *args, **kwargs)

    @transaction.atomic
    def destroy(self, request, *args, **kwargs):
        return super().destroy(request, *args, **kwargs)

    @action(detail=False, url_path=r"by-project/(?P<project_id>\d+)")
    def by_project(self, request, project_id=None):
        project = get_object_or_404(Project, pk=project_id)
        queryset = self.filter_queryset(self.get_queryset().filter(project=project))
        page = self.paginate_queryset(queryset)
        serializer = self.get_serializer(page, many=True)
        return self.get_paginated_response(serializer.data)
