from django.contrib import admin
from django.contrib.auth import views as auth
from django.urls import include, path
from django.views.i18n import JavaScriptCatalog
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from tasks import views
from tasks.api import CategoryViewSet, Profile, ProjectViewSet, Registration, TaskViewSet

router = DefaultRouter()
router.register("tasks", TaskViewSet)
router.register("projects", ProjectViewSet)
router.register("categories", CategoryViewSet)

urlpatterns = [
    path("", views.home, name="home"),
    path("i18n/", include("django.conf.urls.i18n")),
    path("i18n/catalog.js", JavaScriptCatalog.as_view(), name="javascript-catalog"),
    path("board/", views.board, name="board"),
    path("login/", auth.LoginView.as_view(template_name="auth.html", redirect_authenticated_user=True), name="login"),
    path("signup/", views.signup, name="signup"),
    path("logout/", auth.LogoutView.as_view(), name="logout"),
    path("health/", views.health),
    path("about/", views.about),
    path("echo/", views.echo),
    path("tasks/", views.legacy_tasks),
    path("tasks/<int:id>/", views.legacy_tasks),
    path("api/register/", Registration.as_view()),
    path("api/me/", Profile.as_view()),
    path("api/token/", TokenObtainPairView.as_view()),
    path("api/token/refresh/", TokenRefreshView.as_view()),
    path("api-auth/", include("rest_framework.urls")),
    path("api/", include(router.urls)),
    path("admin/", admin.site.urls),
]
