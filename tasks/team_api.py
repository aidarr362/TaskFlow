from django.contrib.auth import get_user_model
from django.shortcuts import get_object_or_404
from django.utils.translation import gettext_lazy as _
from rest_framework import generics, permissions, serializers, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from .access import can_collaborate, is_manager, is_project_member, manages_project, manages_task
from .models import ChecklistItem, Comment, Project, ProjectInvitation, Task


class InvitationSerializer(serializers.ModelSerializer):
    project_name = serializers.CharField(source="project.name", read_only=True)
    owner_name = serializers.CharField(source="project.owner.username", read_only=True)

    class Meta:
        model = ProjectInvitation
        fields = ("id", "project", "project_name", "owner_name", "status", "created_at")


class InviteInput(serializers.Serializer):
    username = serializers.CharField(max_length=150)


class ResponseInput(serializers.Serializer):
    status = serializers.ChoiceField(choices=(
        ProjectInvitation.Status.ACCEPTED, ProjectInvitation.Status.DECLINED,
    ))


class Team(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, pk):
        project = get_object_or_404(Project.objects.select_related("owner"), pk=pk)
        if not (is_project_member(request.user.pk, project) or manages_project(request.user, project)):
            raise PermissionDenied()
        invitations = project.invitations.filter(status=ProjectInvitation.Status.ACCEPTED)
        members = [{"id": project.owner_id, "username": project.owner.username}]
        members.extend(
            {"id": member["recipient_id"], "username": member["recipient__username"]}
            for member in invitations.order_by("recipient__username").values("recipient_id", "recipient__username")
        )
        return Response(members)

    def post(self, request, pk):
        project = get_object_or_404(Project, pk=pk)
        if not manages_project(request.user, project):
            raise PermissionDenied()
        data = InviteInput(data=request.data)
        data.is_valid(raise_exception=True)
        user = get_user_model().objects.filter(username=data.validated_data["username"]).first()
        if user is None:
            raise ValidationError({"username": _("Пользователь не найден.")})
        if user.pk == project.owner_id:
            raise ValidationError({"username": _("Этот пользователь уже в проекте.")})
        invitation, created = ProjectInvitation.objects.get_or_create(project=project, recipient=user)
        if not created:
            changed = ProjectInvitation.objects.filter(
                pk=invitation.pk, status=ProjectInvitation.Status.DECLINED,
            ).update(status=ProjectInvitation.Status.PENDING)
            if not changed:
                raise ValidationError({"username": _("Приглашение уже отправлено или принято.")})
            invitation.refresh_from_db()
        return Response(InvitationSerializer(invitation).data, status=status.HTTP_201_CREATED)


class Invitations(generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = InvitationSerializer

    def get_queryset(self):
        return ProjectInvitation.objects.filter(recipient=self.request.user).select_related("project__owner")


class InvitationResponse(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def patch(self, request, pk):
        invitation = get_object_or_404(ProjectInvitation, pk=pk, recipient=request.user)
        data = ResponseInput(data=request.data)
        data.is_valid(raise_exception=True)
        decision = data.validated_data["status"]
        changed = ProjectInvitation.objects.filter(
            pk=pk, status=ProjectInvitation.Status.PENDING,
        ).update(status=decision)
        if not changed:
            raise ValidationError({"status": _("На приглашение уже ответили.")})
        invitation.status = decision
        return Response(InvitationSerializer(invitation).data)


class ChecklistSerializer(serializers.ModelSerializer):
    class Meta:
        model = ChecklistItem
        fields = ("id", "title", "completed")


class ChecklistCompletion(serializers.Serializer):
    completed = serializers.BooleanField()


class CommentSerializer(serializers.ModelSerializer):
    author_name = serializers.CharField(source="author.username", read_only=True)

    class Meta:
        model = Comment
        fields = ("id", "body", "author", "author_name", "created_at")
        read_only_fields = ("author",)


class TaskCollaboration(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get_task(self, request, pk):
        task = get_object_or_404(Task.objects.select_related("project"), pk=pk)
        if not can_collaborate(request.user, task):
            raise PermissionDenied()
        return task


class TaskDiscussion(TaskCollaboration):
    def get(self, request, pk):
        task = self.get_task(request, pk)
        return Response({
            "checklist": ChecklistSerializer(task.checklist.all(), many=True).data,
            "comments": CommentSerializer(task.comments.select_related("author"), many=True).data,
        })


class AddChecklistItem(TaskCollaboration):
    def post(self, request, pk):
        task = self.get_task(request, pk)
        if not manages_task(request.user, task):
            raise PermissionDenied()
        data = ChecklistSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        data.save(task=task)
        return Response(data.data, status=status.HTTP_201_CREATED)


class EditChecklistItem(TaskCollaboration):
    def patch(self, request, pk, item_id):
        task = self.get_task(request, pk)
        if not (manages_task(request.user, task) or task.assignee_id == request.user.pk):
            raise PermissionDenied()
        item = get_object_or_404(task.checklist, pk=item_id)
        data = ChecklistCompletion(data=request.data)
        data.is_valid(raise_exception=True)
        item.completed = data.validated_data["completed"]
        item.save(update_fields=("completed",))
        return Response(ChecklistSerializer(item).data)

    def delete(self, request, pk, item_id):
        task = self.get_task(request, pk)
        if not manages_task(request.user, task):
            raise PermissionDenied()
        get_object_or_404(task.checklist, pk=item_id).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class AddComment(TaskCollaboration):
    def post(self, request, pk):
        task = self.get_task(request, pk)
        data = CommentSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        data.save(task=task, author=request.user)
        return Response(data.data, status=status.HTTP_201_CREATED)


class DeleteComment(TaskCollaboration):
    def delete(self, request, pk, item_id):
        task = self.get_task(request, pk)
        comment = get_object_or_404(task.comments, pk=item_id)
        if comment.author_id != request.user.pk and not is_manager(request.user):
            raise PermissionDenied()
        comment.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
