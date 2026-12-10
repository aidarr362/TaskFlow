import json

from django.utils.translation import gettext as _
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.csrf import csrf_exempt, ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_POST

from .access import is_manager
from .api import RegistrationSerializer
from .models import Task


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
    return redirect("board")


@login_required
@ensure_csrf_cookie
@require_GET
def board(request):
    return render(request, "board.html", {"manager": is_manager(request.user)})


def signup(request):
    if request.user.is_authenticated:
        return redirect("board")
    context = {"register": True}
    if request.method == "POST":
        serializer = RegistrationSerializer(data=request.POST)
        if serializer.is_valid():
            login(request, serializer.save())
            return redirect("board")
        context["errors"] = serializer.errors
        context["entered"] = {"username": request.POST.get("username"), "email": request.POST.get("email")}
    return render(request, "auth.html", context)
