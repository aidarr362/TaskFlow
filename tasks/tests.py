from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.utils import timezone
from rest_framework.test import APITestCase

from .access import ADMIN_GROUP
from .models import Category, Project, Task


class TaskFlowTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model()
        cls.password = "Local-Test-Token-91!"
        cls.member = users.objects.create_user(username="member", password=cls.password)
        cls.peer = users.objects.create_user(username="peer", password=cls.password)
        cls.manager = users.objects.create_user(username="manager", password=cls.password)
        cls.manager.groups.add(Group.objects.create(name=ADMIN_GROUP))
        cls.project = Project.objects.create(name="Backend", owner=cls.member)
        cls.other_project = Project.objects.create(name="Peer project", owner=cls.peer)
        cls.category = Category.objects.create(name="Құжаттама")
        cls.task = Task.objects.create(
            title="Prepare docs", owner=cls.member, project=cls.project, category=cls.category,
        )

    def setUp(self):
        self.payload = {"title": "Add checks", "project": self.project.pk, "category": self.category.pk}
        self.task_url = f"/api/tasks/{self.task.pk}/"

    def sign_in(self, user):
        self.client.force_authenticate(user=user)

    def test_legacy_routes(self):
        self.assertEqual(self.client.get("/health/").json(), {"status": "ok"})
        self.assertEqual(self.client.get("/", HTTP_ACCEPT="application/json").status_code, 200)
        self.assertEqual(self.client.get("/about/").status_code, 200)
        self.assertEqual(self.client.get("/tasks/").json()["tasks"][0]["id"], self.task.pk)
        self.assertEqual(self.client.get("/tasks/999/").status_code, 404)
        self.assertEqual(self.client.post("/echo/", {"hello": "world"}, format="json").json(), {"hello": "world"})
        self.assertEqual(self.client.post("/echo/", '{"bad"', content_type="application/json").status_code, 400)

    def test_list_and_detail(self):
        result = self.client.get("/api/tasks/")
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json()["results"][0]["id"], self.task.pk)
        self.assertEqual(self.client.get(self.task_url).json()["category_detail"]["name"], self.category.name)

    def test_create_put_and_delete(self):
        self.sign_in(self.member)
        self.payload["owner"] = self.peer.pk
        created = self.client.post("/api/tasks/", self.payload, format="json")
        self.assertEqual(created.status_code, 201, created.data)
        self.assertEqual(created.json()["owner"], self.member.pk)
        path = f"/api/tasks/{created.json()['id']}/"
        edited = self.client.put(path, {**self.payload, "title": "Updated task"}, format="json")
        self.assertEqual(edited.status_code, 200)
        self.assertEqual(edited.json()["title"], "Updated task")
        self.assertEqual(self.client.delete(path).status_code, 204)
        self.assertEqual(self.client.get(path).status_code, 404)

    def test_anonymous_and_invalid_jwt(self):
        self.assertEqual(self.client.post("/api/tasks/", self.payload, format="json").status_code, 401)
        self.client.credentials(HTTP_AUTHORIZATION="Bearer invalid")
        self.assertEqual(self.client.get("/api/me/").status_code, 401)

    def test_owner_and_admin_permissions(self):
        self.sign_in(self.peer)
        self.assertEqual(self.client.patch(self.task_url, {"status": "done"}, format="json").status_code, 403)
        self.assertEqual(self.client.delete(self.task_url).status_code, 403)
        project_url = f"/api/projects/{self.project.pk}/"
        self.assertEqual(self.client.patch(project_url, {"name": "New name"}, format="json").status_code, 403)
        self.assertEqual(self.client.post("/api/categories/", {"name": "Testing"}, format="json").status_code, 403)
        self.sign_in(self.manager)
        self.assertEqual(self.client.post("/api/categories/", {"name": "Testing"}, format="json").status_code, 201)
        self.assertEqual(self.client.patch(self.task_url, {"status": "done"}, format="json").status_code, 200)

    def test_task_validation(self):
        self.sign_in(self.member)
        past = (timezone.localdate() - timedelta(days=1)).isoformat()
        for fields, expected in (
            ({"title": "a"}, "title"), ({"priority": "urgent"}, "priority"),
            ({"due_date": past}, "due_date"), ({"category": 999}, "category"),
            ({"project": self.other_project.pk}, "project"),
        ):
            with self.subTest(expected=expected):
                response = self.client.post("/api/tasks/", {**self.payload, **fields}, format="json")
                self.assertEqual(response.status_code, 400)
                self.assertIn(expected, response.json()["errors"])

    def test_project_crud_and_deletion_guard(self):
        self.sign_in(self.member)
        created = self.client.post("/api/projects/", {"name": "Test project"}, format="json")
        self.assertEqual(created.status_code, 201)
        path = f"/api/projects/{created.json()['id']}/"
        self.assertEqual(self.client.get(path).status_code, 200)
        self.assertEqual(self.client.patch(path, {"name": "Edited project"}, format="json").status_code, 200)
        self.assertEqual(self.client.delete(f"/api/projects/{self.project.pk}/").status_code, 400)
        self.assertEqual(self.client.delete(path).status_code, 204)

    def test_related_filter_search_sort_and_pagination(self):
        for number in range(7):
            Task.objects.create(
                project=self.project, owner=self.member, title=f"Review {number}",
                priority="high", status="todo",
            )
        path = f"/api/tasks/by-project/{self.project.pk}/"
        response = self.client.get(path, {
            "status": "todo", "priority": "high", "search": "Review", "ordering": "-title",
        })
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["count"], 7)
        self.assertEqual(len(data["results"]), 5)
        self.assertEqual(data["results"][0]["title"], "Review 6")
        self.assertIsNotNone(data["next"])
        self.assertEqual(self.client.get("/api/tasks/by-project/999/").status_code, 404)

    def test_registration_and_password_hash(self):
        payload = {"username": "newbie", "email": "newbie@example.invalid", "password": self.password}
        result = self.client.post("/api/register/", payload, format="json")
        self.assertEqual(result.status_code, 201, result.data)
        self.assertNotIn("password", result.json())
        user = get_user_model().objects.get(username="newbie")
        self.assertTrue(user.check_password(self.password))
        self.assertNotEqual(user.password, self.password)
        self.assertEqual(self.client.post("/api/register/", payload, format="json").status_code, 400)
        self.assertEqual(self.client.post("/api/register/", {**payload, "email": "bad"}, format="json").status_code, 400)

    def test_jwt_login_refresh_and_profile(self):
        response = self.client.post(
            "/api/token/", {"username": self.member.username, "password": self.password}, format="json",
        )
        self.assertEqual(response.status_code, 200)
        tokens = response.json()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
        self.assertEqual(self.client.get("/api/me/").json()["username"], self.member.username)
        refreshed = self.client.post("/api/token/refresh/", {"refresh": tokens["refresh"]}, format="json")
        self.assertEqual(refreshed.status_code, 200)
        self.assertIn("access", refreshed.json())

    def test_board_requires_browser_session_and_redirects_after_login(self):
        self.assertRedirects(self.client.get("/board/"), "/login/?next=/board/")
        self.assertContains(self.client.get("/login/"), "Қош келдіңіз")
        self.assertContains(self.client.get("/signup/"), "Тіркелу")
        self.assertTrue(self.client.login(username=self.member.username, password=self.password))
        self.assertContains(self.client.get("/board/"), "Тапсырмалар тақтасы")

    def test_switch_to_russian_and_back(self):
        response = self.client.post("/i18n/setlang/", {"language": "ru", "next": "/login/"})
        self.assertRedirects(response, "/login/")
        self.assertEqual(response.cookies["django_language"].value, "ru")
        self.assertContains(self.client.get("/login/"), "С возвращением")
        self.assertTrue(self.client.login(username=self.member.username, password=self.password))
        self.assertContains(self.client.get("/board/"), "Доска задач")

        response = self.client.post("/i18n/setlang/", {"language": "kk", "next": "/board/"})
        self.assertRedirects(response, "/board/")
        self.assertContains(self.client.get("/board/"), "Тапсырмалар тақтасы")

    def test_kazakh_javascript_and_api_messages(self):
        catalog = self.client.get("/i18n/catalog.js")
        self.assertEqual(catalog.status_code, 200)
        self.assertContains(catalog, r"\u0410\u044f\u049b\u0442\u0430\u043b\u0434\u044b")
        response = self.client.get("/tasks/999/")
        self.assertEqual(response.json()["detail"], "Тапсырма табылмады.")

    def test_project_invitation_requires_acceptance_and_is_private(self):
        path = f"/api/projects/{self.project.pk}/team/"
        self.sign_in(self.peer)
        self.assertEqual(self.client.get(path).status_code, 403)
        self.assertEqual(self.client.post(path, {"username": "member"}).status_code, 403)
        self.sign_in(self.member)
        invite = self.client.post(path, {"username": self.peer.username}, format="json")
        self.assertEqual(invite.status_code, 201, invite.data)
        self.assertEqual(invite.json()["status"], "pending")
        invitation_url = f"/api/invitations/{invite.json()['id']}/"
        self.assertEqual(self.client.patch(invitation_url, {"status": "accepted"}).status_code, 404)
        self.assertEqual(self.client.post(path, {"username": self.peer.username}).status_code, 400)
        self.sign_in(self.peer)
        self.assertEqual(self.client.get(path).status_code, 403)
        self.assertEqual(self.client.get("/api/invitations/").json()["results"][0]["id"], invite.json()["id"])
        self.assertEqual(self.client.patch(invitation_url, {"status": "accepted"}).status_code, 200)
        self.assertEqual(self.client.patch(invitation_url, {"status": "declined"}).status_code, 400)
        self.assertEqual({member["id"] for member in self.client.get(path).json()}, {self.peer.pk, self.member.pk})
        response = self.client.post("/api/tasks/", self.payload, format="json")
        self.assertEqual(response.status_code, 201, response.data)

    def test_assignment_is_limited_to_members_and_status_permission(self):
        self.sign_in(self.member)
        result = self.client.patch(self.task_url, {"assignee": self.peer.pk}, format="json")
        self.assertEqual(result.status_code, 400)
        self.project.invitations.create(recipient=self.peer, status="accepted")
        result = self.client.patch(self.task_url, {"assignee": self.peer.pk}, format="json")
        self.assertEqual(result.status_code, 200, result.data)
        self.assertEqual(result.json()["assignee_name"], self.peer.username)
        self.sign_in(self.peer)
        self.assertEqual(self.client.patch(self.task_url, {"title": "Changed title"}).status_code, 403)
        self.assertEqual(self.client.delete(self.task_url).status_code, 403)
        self.assertEqual(self.client.patch(self.task_url, {"status": "done"}).status_code, 200)
        self.sign_in(self.member)
        self.assertEqual(self.client.patch(self.task_url, {"assignee": None}, format="json").status_code, 200)

    def test_checklist_and_comment_permissions(self):
        self.sign_in(self.peer)
        self.assertEqual(self.client.get(self.task_url + "collaboration/").status_code, 403)
        self.project.invitations.create(recipient=self.peer, status="accepted")
        self.task.assignee = self.peer
        self.task.save(update_fields=["assignee"])
        self.assertEqual(self.client.post(self.task_url + "checklist/", {"title": "Item"}).status_code, 403)
        comment = self.client.post(self.task_url + "comments/", {"body": "Good work"})
        self.assertEqual(comment.status_code, 201, comment.data)
        self.sign_in(self.member)
        comment_path = f"{self.task_url}comments/{comment.json()['id']}/"
        self.assertEqual(self.client.delete(comment_path).status_code, 403)
        item = self.client.post(self.task_url + "checklist/", {"title": "Review the app"})
        self.assertEqual(item.status_code, 201, item.data)
        item_path = f"{self.task_url}checklist/{item.json()['id']}/"
        self.sign_in(self.peer)
        self.assertEqual(self.client.patch(item_path, {"completed": True}).status_code, 200)
        self.assertEqual(self.client.delete(item_path).status_code, 403)
        discussion = self.client.get(self.task_url + "collaboration/").json()
        self.assertTrue(discussion["checklist"][0]["completed"])
        self.assertEqual(discussion["comments"][0]["author_name"], self.peer.username)
        self.assertEqual(self.client.delete(comment_path).status_code, 204)

    def test_workspace_pages_require_login(self):
        self.assertRedirects(self.client.get("/"), "/overview/", fetch_redirect_response=False)
        for url in ("/overview/", "/projects/", "/my-tasks/"):
            with self.subTest(url=url):
                self.assertRedirects(self.client.get(url), f"/login/?next={url}")

    def test_workspace_pages_show_project_progress_and_only_personal_tasks(self):
        Task.objects.create(title="Peer private workload", owner=self.peer, project=self.other_project)
        Task.objects.create(
            title="Assigned workspace task", owner=self.peer, assignee=self.member,
            project=self.other_project, status=Task.Status.IN_PROGRESS,
        )
        Task.objects.create(title="Done workspace task", owner=self.member, project=self.project, status="done")
        self.client.force_login(self.member)
        overview = self.client.get("/overview/")
        self.assertContains(overview, "Шолу")
        self.assertContains(overview, self.project.name)
        self.assertNotContains(overview, self.other_project.name)
        self.assertContains(self.client.get("/projects/"), self.other_project.name)
        self.assertNotContains(self.client.get("/projects/?scope=mine"), self.other_project.name)
        tasks = self.client.get("/my-tasks/")
        self.assertContains(tasks, "Assigned workspace task")
        self.assertNotContains(tasks, "Peer private workload")
        completed = self.client.get("/my-tasks/?status=done")
        self.assertContains(completed, "Done workspace task")
        self.assertNotContains(completed, "Assigned workspace task")
