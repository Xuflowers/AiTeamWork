"""T5 管理员用户列表与启停测试。

接缝（已与用户确认）：HTTP API 边界。
"""
from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from .models import UserProfile

User = get_user_model()

LIST_URL = "/api/v1/admin/users"
LOGIN_URL = "/api/v1/auth/login"


def make_user(username, password="123456", role=UserProfile.ROLE_USER):
    user = User.objects.create_user(username=username, password=password)
    if role != UserProfile.ROLE_USER:
        user.profile.role = role
        user.profile.save(update_fields=["role"])
    return user


def auth_headers(client, username, password="123456"):
    resp = client.post(LOGIN_URL, {"username": username, "password": password}, format="json")
    return {"HTTP_AUTHORIZATION": f"Bearer {resp.data['data']['token']}"}


class AdminUserListTests(APITestCase):
    def setUp(self):
        self.admin = make_user("site_admin", role=UserProfile.ROLE_ADMIN)
        self.headers = auth_headers(self.client, "site_admin")

    def test_admin_lists_users_with_list_and_total(self):
        make_user("alice")
        make_user("bob")

        resp = self.client.get(LIST_URL, **self.headers)

        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["code"], 0)
        self.assertEqual(resp.data["data"]["total"], User.objects.count())
        usernames = {u["username"] for u in resp.data["data"]["list"]}
        self.assertTrue({"site_admin", "alice", "bob"}.issubset(usernames))

    def test_list_item_has_username_role_status_created_at_and_no_password(self):
        make_user("alice")

        resp = self.client.get(LIST_URL, **self.headers)
        item = next(u for u in resp.data["data"]["list"] if u["username"] == "alice")

        self.assertEqual(item["role"], "USER")
        self.assertEqual(item["status"], "ACTIVE")
        self.assertIn("created_at", item)
        self.assertNotIn("password", item)

    def test_list_is_ordered_by_join_desc(self):
        make_user("alice")
        make_user("bob")

        resp = self.client.get(LIST_URL, **self.headers)
        usernames = [u["username"] for u in resp.data["data"]["list"]]

        # 按注册时间倒序：最新创建的 bob 排第一
        self.assertEqual(usernames[0], "bob")

    def test_pagination_page_and_size(self):
        for i in range(5):
            make_user(f"u{i}")

        resp = self.client.get(f"{LIST_URL}?page=1&size=2", **self.headers)

        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.data["data"]["list"]), 2)

    def test_invalid_page_returns_40001(self):
        resp = self.client.get(f"{LIST_URL}?page=0&size=20", **self.headers)
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.data["code"], 40001)

    def test_invalid_size_returns_40001(self):
        resp = self.client.get(f"{LIST_URL}?page=1&size=abc", **self.headers)
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.data["code"], 40001)

    def test_normal_user_gets_403(self):
        make_user("normal")
        normal_headers = auth_headers(self.client, "normal")

        resp = self.client.get(LIST_URL, **normal_headers)

        self.assertEqual(resp.status_code, 403)
        self.assertEqual(resp.data["code"], 40301)
        self.assertIsNone(resp.data["data"])


class AdminUserStatusTests(APITestCase):
    def setUp(self):
        self.admin = make_user("site_admin", role=UserProfile.ROLE_ADMIN)
        self.headers = auth_headers(self.client, "site_admin")

    def status_url(self, pk):
        return f"/api/v1/admin/users/{pk}/status"

    def test_admin_disables_user(self):
        target = make_user("victim")

        resp = self.client.patch(self.status_url(target.pk), {"status": "DISABLED"}, format="json", **self.headers)

        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["code"], 0)
        self.assertEqual(resp.data["data"]["status"], "DISABLED")
        target.profile.refresh_from_db()
        self.assertEqual(target.profile.status, "DISABLED")

    def test_admin_reenables_user(self):
        target = make_user("victim")
        target.profile.status = "DISABLED"
        target.profile.save(update_fields=["status"])

        resp = self.client.patch(self.status_url(target.pk), {"status": "ACTIVE"}, format="json", **self.headers)

        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["data"]["status"], "ACTIVE")
        target.profile.refresh_from_db()
        self.assertEqual(target.profile.status, "ACTIVE")

    def test_disabled_user_token_is_rejected_immediately(self):
        target = make_user("victim")
        victim_headers = auth_headers(self.client, "victim")

        self.client.patch(self.status_url(target.pk), {"status": "DISABLED"}, format="json", **self.headers)

        # 用旧的 victim token 再访问，应 401
        resp = self.client.get(LIST_URL, **victim_headers)
        self.assertEqual(resp.status_code, 401)
        self.assertEqual(resp.data["code"], 40101)

    def test_missing_user_returns_40401(self):
        resp = self.client.patch(self.status_url(99999), {"status": "DISABLED"}, format="json", **self.headers)
        self.assertEqual(resp.status_code, 404)
        self.assertEqual(resp.data["code"], 40401)

    def test_admin_cannot_change_own_status(self):
        resp = self.client.patch(self.status_url(self.admin.pk), {"status": "DISABLED"}, format="json", **self.headers)
        self.assertEqual(resp.status_code, 403)
        self.assertEqual(resp.data["code"], 40301)

    def test_normal_user_cannot_change_status(self):
        make_user("normal")
        normal_headers = auth_headers(self.client, "normal")
        target = make_user("victim")

        resp = self.client.patch(self.status_url(target.pk), {"status": "DISABLED"}, format="json", **normal_headers)
        self.assertEqual(resp.status_code, 403)
        self.assertEqual(resp.data["code"], 40301)
