"""M3 闯关模式测试（票 #24：关卡列表）。

接缝（已与用户确认）：HTTP API 边界 —— 只通过 /api/v1/levels 观察外部行为，
不 mock 数据库、不 mock 服务层，用真实 JWT 令牌鉴权（与 M1 一致）。
"""
from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from poems.models import Poem
from poets.models import Poet

from .models import ChallengeRecord

User = get_user_model()

LEVELS_URL = "/api/v1/levels"
LOGIN_URL = "/api/v1/auth/login"


def make_user(username, password="123456"):
    return User.objects.create_user(username=username, password=password)


def auth_headers(client, username, password="123456"):
    resp = client.post(
        LOGIN_URL, {"username": username, "password": password}, format="json"
    )
    return {"HTTP_AUTHORIZATION": f"Bearer {resp.data['data']['token']}"}


def seed_poems(count, poet=None):
    """造 count 首诗词，正文含 4 句，供闯关出题使用。"""
    if poet is None:
        poet = Poet.objects.create(name="李白", dynasty="唐", birth_year=701)
    for index in range(count):
        Poem.objects.create(
            poet=poet,
            title=f"测试诗{index}",
            content=f"第一句{index}\n第二句{index}\n第三句{index}\n第四句{index}",
        )


class LevelListTests(APITestCase):
    """GET /api/v1/levels/ —— 动态关卡列表（SPEC §4.2 接口 #9）"""

    def setUp(self):
        self.user = make_user("tester")
        self.headers = auth_headers(self.client, "tester")

    def test_level_count_is_poem_total_divided_by_five(self):
        """11 首诗词 → 2 关（不足 5 首的余数不成关）。"""
        seed_poems(11)

        resp = self.client.get(LEVELS_URL, **self.headers)

        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["code"], 0)
        self.assertEqual(resp.data["data"]["total"], 2)

    def test_level_list_is_empty_when_poem_library_is_empty(self):
        """诗词库为空 → 0 关，接口仍正常响应。"""
        resp = self.client.get(LEVELS_URL, **self.headers)

        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["code"], 0)
        self.assertEqual(resp.data["data"]["total"], 0)
        self.assertEqual(resp.data["data"]["list"], [])

    def test_level_entry_exposes_full_card_fields(self):
        """关卡条目含序号、名称、难度、题数、满分。"""
        seed_poems(5)

        resp = self.client.get(LEVELS_URL, **self.headers)
        first = resp.data["data"]["list"][0]

        self.assertEqual(first["level_index"], 0)
        self.assertEqual(first["name"], "第 1 关")
        self.assertGreaterEqual(first["difficulty"], 1)
        self.assertLessEqual(first["difficulty"], 5)
        self.assertEqual(first["question_count"], 5)
        self.assertEqual(first["max_score"], 100)

    def test_response_carries_pass_score_and_question_count(self):
        """通关线与每题题数在响应层级给出，而非逐条目重复。"""
        seed_poems(10)

        resp = self.client.get(LEVELS_URL, **self.headers)
        data = resp.data["data"]

        self.assertEqual(data["pass_score"], 60)
        self.assertEqual(data["questions_per_level"], 5)
        self.assertNotIn("pass_score", data["list"][0])

    def test_unattempted_level_shows_zero_best_score(self):
        """未作答关卡：最高分 0，attempted 与 passed 均为假。"""
        seed_poems(5)

        resp = self.client.get(LEVELS_URL, **self.headers)
        first = resp.data["data"]["list"][0]

        self.assertEqual(first["best_score"], 0)
        self.assertFalse(first["attempted"])
        self.assertFalse(first["passed"])

    def test_passed_level_is_flagged(self):
        """已通关关卡：passed 为真，并带回历史最高分。"""
        seed_poems(5)
        ChallengeRecord.objects.create(
            user_id=self.user.pk, level_index=0, score=80, max_score=100, passed=True,
        )

        resp = self.client.get(LEVELS_URL, **self.headers)
        first = resp.data["data"]["list"][0]

        self.assertTrue(first["passed"])
        self.assertTrue(first["attempted"])
        self.assertEqual(first["best_score"], 80)

    def test_passed_is_derived_from_score_not_stored_flag(self):
        """通关状态由「最高分 ≥ 60」推导，不信任库里可能失真的 passed 列。"""
        seed_poems(5)
        ChallengeRecord.objects.create(
            user_id=self.user.pk, level_index=0, score=80, max_score=100, passed=False,
        )

        resp = self.client.get(LEVELS_URL, **self.headers)
        first = resp.data["data"]["list"][0]

        self.assertTrue(first["passed"], "分数 80 已达通关线，passed 应为真")

    def test_level_list_requires_authentication(self):
        """未登录 → 401 与错误码 40101。"""
        seed_poems(5)

        resp = self.client.get(LEVELS_URL)

        self.assertEqual(resp.status_code, 401)
        self.assertEqual(resp.data["code"], 40101)
