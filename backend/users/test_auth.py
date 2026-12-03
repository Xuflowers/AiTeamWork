"""T3 登录/登出与令牌认证测试。

接缝（已与用户确认）：HTTP API 边界。
"""
import datetime

import jwt
from django.conf import settings
from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

User = get_user_model()

LOGIN_URL = "/api/v1/auth/login"
LOGOUT_URL = "/api/v1/auth/logout"


def make_user(username, password="123456", **extra):
    user = User.objects.create_user(username=username, password=password, **extra)
    return user


def login(client, username, password):
    return client.post(LOGIN_URL, {"username": username, "password": password}, format="json")


class LoginSuccessTests(APITestCase):
    def test_login_returns_token_and_user(self):
        make_user("alice")

        resp = login(self.client, "alice", "123456")

        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["code"], 0)
        data = resp.data["data"]
        self.assertIn("token", data)
        self.assertEqual(data["user"]["username"], "alice")
        self.assertEqual(data["user"]["role"], "USER")
        self.assertEqual(data["user"]["status"], "ACTIVE")

    def test_token_payload_contains_identity_and_expiry(self):
        make_user("alice")

        token = login(self.client, "alice", "123456").data["data"]["token"]
        payload = jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])

        user = User.objects.get(username="alice")
        self.assertEqual(payload["user_id"], user.pk)
        self.assertEqual(payload["username"], "alice")
        self.assertEqual(payload["role"], "USER")
        self.assertIn("iat", payload)
        self.assertIn("exp", payload)
        lifetime = payload["exp"] - payload["iat"]
        self.assertEqual(lifetime, settings.JWT_EXPIRE_HOURS * 3600)


class LoginFailureTests(APITestCase):
    def test_wrong_password_returns_40101(self):
        make_user("alice")

        resp = login(self.client, "alice", "wrong")

        self.assertEqual(resp.status_code, 401)
        self.assertEqual(resp.data["code"], 40101)
        self.assertIn("用户名或密码错误", resp.data["message"])

    def test_unknown_username_returns_same_40101(self):
        resp = login(self.client, "ghost", "whatever")

        self.assertEqual(resp.status_code, 401)
        self.assertEqual(resp.data["code"], 40101)
        self.assertIn("用户名或密码错误", resp.data["message"])

    def test_disabled_user_login_returns_40101(self):
        user = make_user("frozen")
        user.profile.status = "DISABLED"
        user.profile.save(update_fields=["status"])

        resp = login(self.client, "frozen", "123456")

        self.assertEqual(resp.status_code, 401)
        self.assertEqual(resp.data["code"], 40101)
        self.assertIn("账号已禁用", resp.data["message"])


class TokenAuthTests(APITestCase):
    """需要一个受保护接口来验证令牌；复用登出接口（需登录）。"""

    def test_missing_token_returns_40101(self):
        resp = self.client.post(LOGOUT_URL, format="json")
        self.assertEqual(resp.status_code, 401)
        self.assertEqual(resp.data["code"], 40101)

    def test_valid_token_allows_logout(self):
        make_user("alice")
        token = login(self.client, "alice", "123456").data["data"]["token"]

        resp = self.client.post(LOGOUT_URL, format="json", HTTP_AUTHORIZATION=f"Bearer {token}")

        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["code"], 0)

    def test_tampered_token_returns_40101(self):
        make_user("alice")
        token = login(self.client, "alice", "123456").data["data"]["token"]
        tampered = token[:-4] + ("0000" if token[-4:] != "0000" else "1111")

        resp = self.client.post(LOGOUT_URL, format="json", HTTP_AUTHORIZATION=f"Bearer {tampered}")

        self.assertEqual(resp.status_code, 401)
        self.assertEqual(resp.data["code"], 40101)

    def test_malformed_header_returns_40101(self):
        resp = self.client.post(LOGOUT_URL, format="json", HTTP_AUTHORIZATION="Bearer")
        self.assertEqual(resp.status_code, 401)
        self.assertEqual(resp.data["code"], 40101)

    def test_expired_token_returns_40101(self):
        make_user("alice")
        now = datetime.datetime.now(datetime.timezone.utc)
        payload = {
            "user_id": User.objects.get(username="alice").pk,
            "username": "alice",
            "role": "USER",
            "iat": now - datetime.timedelta(hours=settings.JWT_EXPIRE_HOURS + 1),
            "exp": now - datetime.timedelta(hours=1),
        }
        expired = jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)

        resp = self.client.post(LOGOUT_URL, format="json", HTTP_AUTHORIZATION=f"Bearer {expired}")

        self.assertEqual(resp.status_code, 401)
        self.assertEqual(resp.data["code"], 40101)

    def test_disabled_user_token_is_rejected_immediately(self):
        user = make_user("frozen")
        token = login(self.client, "frozen", "123456").data["data"]["token"]

        user.profile.status = "DISABLED"
        user.profile.save(update_fields=["status"])

        resp = self.client.post(LOGOUT_URL, format="json", HTTP_AUTHORIZATION=f"Bearer {token}")

        self.assertEqual(resp.status_code, 401)
        self.assertEqual(resp.data["code"], 40101)
