import json

from django.utils.translation import gettext as _
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Case, Count, Exists, F, OuterRef, Q, Value, When
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt, ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_POST

from .access import is_manager
from .api import RegistrationSerializer
from .models import Project, ProjectInvitation, Task


@require_GET
def health(request):
    return JsonResponse({"status": "ok"})


@require_GET
def about(request):
    return JsonResponse({"project": "TaskFlow", "description": _("Управление проектами и задачами")})


@require_GET
def legacy_tasks(request, id=None):
    fields = ("id", "title", "description", "status", "priority", "created_at")
    if id is None:
        return JsonResponse({"tasks": list(Task.objects.values(*fields))})
    task = Task.objects.filter(pk=id).values(*fields).first()
    if task is None:
        return JsonResponse({"detail": _("Задача не найдена.")}, status=404)
    return JsonResponse(task)


@csrf_exempt
@require_POST
def echo(request):
    # This teaching route echoes input without changing any application state.
    try:
        data = json.loads(request.body)
    except (ValueError, UnicodeError):
        return JsonResponse({"detail": _("Некорректный JSON.")}, status=400)
    try:
        return JsonResponse(data, safe=False, json_dumps_params={"allow_nan": False})
    except ValueError:
        return JsonResponse({"detail": _("Некорректный JSON.")}, status=400)


@require_GET
def home(request):
    if "application/json" in request.headers.get("Accept", ""):
        return JsonResponse({"project": "TaskFlow", "api": "/api/"})
    return redirect("overview")


@login_required
@ensure_csrf_cookie
@require_GET
def board(request):
    return render(request, "board.html", {"manager": is_manager(request.user)})


def personal_tasks(user):
    return Task.objects.filter(Q(owner=user) | Q(assignee=user)).select_related("project", "category")


def with_deadlines(tasks, today):
    return tasks.annotate(
        overdue=Case(
            When(Q(due_date__lt=today) & ~Q(status=Task.Status.DONE), then=Value(True)),
            default=Value(False),
        ),
    ).order_by("-overdue", F("due_date").asc(nulls_last=True), "pk")


def projects_for(user):
    accepted = ProjectInvitation.objects.filter(
        project_id=OuterRef("pk"), recipient=user, status=ProjectInvitation.Status.ACCEPTED,
    )
    return Project.objects.select_related("owner").annotate(
        in_team=Exists(accepted),
        total=Count("tasks"),
        completed=Count("tasks", filter=Q(tasks__status=Task.Status.DONE)),
    ).order_by("-in_team", "name", "pk")


def project_cards(projects):
    cards = list(projects)
    for project in cards:
        project.completion = round(100 * project.completed / project.total) if project.total else 0
    return cards


@login_required
@require_GET
def overview(request):
    user = request.user
    today = timezone.localdate()
    tasks = personal_tasks(user)
    active = tasks.exclude(status=Task.Status.DONE)
    active_projects = projects_for(user).filter(Q(owner=user) | Q(in_team=True))
    counts = tasks.aggregate(
        total=Count("pk"),
        in_progress=Count("pk", filter=Q(status=Task.Status.IN_PROGRESS)),
        completed=Count("pk", filter=Q(status=Task.Status.DONE)),
        overdue=Count("pk", filter=Q(due_date__lt=today) & ~Q(status=Task.Status.DONE)),
    )
    return render(request, "overview.html", {
        "section": "overview", "page_title": _("Обзор"), "manager": is_manager(user), "today": today, "counts": counts,
        "deadlines": with_deadlines(active.filter(due_date__isnull=False), today)[:6],
        "projects": project_cards(active_projects[:3]),
    })


@login_required
@require_GET
def workspace_projects(request):
    user = request.user
    queryset = projects_for(user)
    mine = request.GET.get("scope") == "mine"
    if mine:
        queryset = queryset.filter(Q(owner=user) | Q(in_team=True))
    page = Paginator(queryset, 12).get_page(request.GET.get("page"))
    page.object_list = project_cards(page.object_list)
    return render(request, "projects.html", {
        "section": "projects", "page_title": _("Проекты"), "manager": is_manager(user), "page": page, "mine": mine,
        "page_query": "scope=mine" if mine else "",
    })


@login_required
@require_GET
def my_tasks(request):
    user = request.user
    today = timezone.localdate()
    status = request.GET.get("status", "")
    queryset = personal_tasks(user)
    if status in Task.Status.values:
        queryset = queryset.filter(status=status)
    elif status == "overdue":
        queryset = queryset.filter(due_date__lt=today).exclude(status=Task.Status.DONE)
    else:
        status = ""
    page = Paginator(with_deadlines(queryset, today), 15).get_page(request.GET.get("page"))
    return render(request, "my_tasks.html", {
        "section": "my_tasks", "page_title": _("Мои задачи"), "manager": is_manager(user), "page": page, "status": status,
        "statuses": Task.Status.choices,
        "page_query": "status=" + status if status else "",
    })


def signup(request):
    if request.user.is_authenticated:
        return redirect("overview")
    context = {"register": True}
    if request.method == "POST":
        serializer = RegistrationSerializer(data=request.POST)
        if serializer.is_valid():
            login(request, serializer.save())
            return redirect("overview")
        context["errors"] = serializer.errors
        context["entered"] = {"username": request.POST.get("username"), "email": request.POST.get("email")}
    return render(request, "auth.html", context)
