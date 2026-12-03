"""T2 注册接口测试。

接缝（已与用户确认）：HTTP API 边界——打真实 URL，只断言外部可观察行为：
HTTP 状态码、统一响应体 {code, message, data}、以及数据库里最终落下的账号状态。
"""
from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

User = get_user_model()

URL = "/api/v1/auth/register"


class RegisterSuccessTests(APITestCase):
    def test_valid_register_returns_201_with_user_fields(self):
        resp = self.client.post(
            URL,
            {"username": "newuser", "password": "123456", "confirm_password": "123456"},
            format="json",
        )

        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.data["code"], 0)
        data = resp.data["data"]
        self.assertEqual(data["username"], "newuser")
        self.assertEqual(data["role"], "USER")
        self.assertEqual(data["status"], "ACTIVE")
        self.assertIn("created_at", data)
        self.assertNotIn("password", data)
        self.assertNotIn("confirm_password", data)

    def test_registered_user_uses_bcrypt_hash(self):
        self.client.post(
            URL,
            {"username": "hashed", "password": "123456", "confirm_password": "123456"},
            format="json",
        )

        user = User.objects.get(username="hashed")
        self.assertTrue(user.password.startswith("bcrypt_sha256$"))
        self.assertTrue(user.check_password("123456"))


class RegisterFailureTests(APITestCase):
    def test_duplicate_username_returns_40001(self):
        User.objects.create_user(username="dup", password="123456")

        resp = self.client.post(
            URL,
            {"username": "DUP", "password": "123456", "confirm_password": "123456"},
            format="json",
        )

        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.data["code"], 40001)
        self.assertIn("用户名已存在", resp.data["message"])
        self.assertIsNone(resp.data["data"])

    def test_password_mismatch_returns_40001(self):
        resp = self.client.post(
            URL,
            {"username": "mismatch", "password": "123456", "confirm_password": "654321"},
            format="json",
        )

        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.data["code"], 40001)
        self.assertIn("两次输入的密码不一致", resp.data["message"])
        self.assertIn("confirm_password", resp.data["message"])

    def test_short_password_returns_40001(self):
        resp = self.client.post(
            URL,
            {"username": "short", "password": "12345", "confirm_password": "12345"},
            format="json",
        )

        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.data["code"], 40001)
        self.assertIn("password", resp.data["message"])

    def test_missing_fields_returns_40001_listing_each(self):
        resp = self.client.post(URL, {}, format="json")

        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.data["code"], 40001)
        for field in ("username", "password", "confirm_password"):
            self.assertIn(field, resp.data["message"])
        self.assertIsNone(resp.data["data"])
