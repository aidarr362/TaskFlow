from .models import ProjectInvitation

ADMIN_GROUP = "TaskFlow Administrators"


def is_manager(user):
    return user.is_authenticated and (
        user.is_superuser or user.groups.filter(name=ADMIN_GROUP).exists()
    )


def is_project_member(user_id, project):
    return user_id is not None and (
        project.owner_id == user_id
        or project.invitations.filter(recipient_id=user_id, status=ProjectInvitation.Status.ACCEPTED).exists()
    )


def manages_project(user, project):
    return user.is_authenticated and (project.owner_id == user.pk or is_manager(user))


def manages_task(user, task):
    return user.is_authenticated and (task.owner_id == user.pk or manages_project(user, task.project))


def can_collaborate(user, task):
    return user.is_authenticated and (
        task.owner_id == user.pk
        or task.assignee_id == user.pk
        or is_project_member(user.pk, task.project)
        or is_manager(user)
    )
