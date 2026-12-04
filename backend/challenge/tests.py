"""M3 闯关模式测试。

接缝（已与用户确认）：HTTP API 边界 —— 只通过 /api/v1/ 下的接口观察外部行为，
不 mock 数据库、不 mock 服务层，用真实 JWT 令牌鉴权（与 M1 一致）。

覆盖：
- 票 #24：关卡列表 GET /api/v1/levels
- 票 #25：出题 GET /api/v1/challenge/{levelIndex}
"""
from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from poems.models import Poem
from poets.models import Poet

from .models import ChallengeRecord

User = get_user_model()

LEVELS_URL = "/api/v1/levels"
DETAIL_URL = "/api/v1/challenge/{level}"
LOGIN_URL = "/api/v1/auth/login"

QUESTION_TYPES = {"choice", "judge", "fill", "match", "arrange"}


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


def seed_poems_multi_poet():
    """多处诗人 + 多首诗词，保证五种题型都能凑出素材。

    匹配题要求 4 首诗词对应不同作者，因此至少需要 4 位诗人。
    """
    poets = [
        Poet.objects.create(name="李白", dynasty="唐", birth_year=701),
        Poet.objects.create(name="杜甫", dynasty="唐", birth_year=712),
        Poet.objects.create(name="王维", dynasty="唐", birth_year=701),
        Poet.objects.create(name="白居易", dynasty="唐", birth_year=772),
    ]
    titles = ["静夜思", "春望", "相思", "忆江南", "望庐山瀑布"]
    lines = [
        "床前明月光\n疑是地上霜\n举头望明月\n低头思故乡",
        "国破山河在\n城春草木深\n感时花溅泪\n恨别鸟惊心",
        "红豆生南国\n春来发几枝\n愿君多采撷\n此物最相思",
        "江南好\n风景旧曾谙\n日出江花红胜火\n春来江水绿如蓝",
        "日照香炉生紫烟\n遥看瀑布挂前川\n飞流直下三千尺\n疑是银河落九天",
    ]
    for index, (title, content) in enumerate(zip(titles, lines)):
        Poem.objects.create(
            poet=poets[index % len(poets)],
            title=title,
            content=content,
        )


class LevelListTests(APITestCase):
    """GET /api/v1/levels —— 动态关卡列表（SPEC §4.2 接口 #9）"""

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


class ChallengeDetailTests(APITestCase):
    """GET /api/v1/challenge/{levelIndex} —— 第 N 关的 5 道随机题（接口 #10）"""

    def setUp(self):
        self.user = make_user("tester")
        self.headers = auth_headers(self.client, "tester")
        seed_poems_multi_poet()

    def _detail(self, level=0):
        return self.client.get(DETAIL_URL.format(level=level), **self.headers)

    def test_returns_five_questions(self):
        """每关 5 道题。"""
        resp = self._detail()

        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["code"], 0)
        self.assertEqual(len(resp.data["data"]["questions"]), 5)

    def test_question_types_are_five_distinct_kinds(self):
        """5 题题型互不重复，且覆盖全部五种题型。"""
        resp = self._detail()
        types = [q["type"] for q in resp.data["data"]["questions"]]

        self.assertEqual(len(types), len(set(types)), f"题型重复：{types}")
        self.assertEqual(set(types), QUESTION_TYPES)

    def test_question_payload_fields(self):
        """每题含题目标识、题型、中文题型标签、题干。"""
        resp = self._detail()

        for question in resp.data["data"]["questions"]:
            self.assertTrue(question["question_id"])
            self.assertIn(question["type"], QUESTION_TYPES)
            self.assertTrue(question["type_label"])
            self.assertTrue(question["stem"])

    def test_answers_and_analysis_are_not_leaked(self):
        """出题响应不得包含答案与解析，防止查看网络响应作弊。"""
        resp = self._detail()

        for question in resp.data["data"]["questions"]:
            self.assertNotIn("answer", question)
            self.assertNotIn("analysis", question)

    def test_level_is_reproducible(self):
        """同一关连续两次请求，题目标识与顺序完全一致。"""
        first = self._detail()
        second = self._detail()

        ids_first = [q["question_id"] for q in first.data["data"]["questions"]]
        ids_second = [q["question_id"] for q in second.data["data"]["questions"]]
        self.assertEqual(ids_first, ids_second)

    def test_level_carries_meta_fields(self):
        """关卡详情带回序号、名称、难度、满分、通关线、每题分值、最高分与通关状态。"""
        ChallengeRecord.objects.create(
            user_id=self.user.pk, level_index=0, score=60, max_score=100, passed=True,
        )

        data = self._detail().data["data"]

        self.assertEqual(data["level_index"], 0)
        self.assertEqual(data["name"], "第 1 关")
        self.assertGreaterEqual(data["difficulty"], 1)
        self.assertEqual(data["max_score"], 100)
        self.assertEqual(data["pass_score"], 60)
        self.assertEqual(data["points_per_question"], 20)
        self.assertEqual(data["best_score"], 60)
        self.assertTrue(data["passed"])

    def test_out_of_range_level_returns_40401(self):
        """关卡序号越界 → 404 与错误码 40401。"""
        resp = self._detail(level=99)

        self.assertEqual(resp.status_code, 404)
        self.assertEqual(resp.data["code"], 40401)

    def test_requires_authentication(self):
        """未登录 → 401 与错误码 40101。"""
        resp = self.client.get(DETAIL_URL.format(level=0))

        self.assertEqual(resp.status_code, 401)
        self.assertEqual(resp.data["code"], 40101)
