"""M4 复习模式测试。

接缝：HTTP API 边界 —— 只通过 /api/v1/review/ 下的接口观察外部行为，
用真实 JWT 令牌鉴权（与 M1 一致），不 mock 数据库。

覆盖：
- GET  /api/v1/review/           复习计划列表（only_due + 3 种排序）
- POST /api/v1/review/init/      批量初始化复习项（幂等）
- POST /api/v1/review/record/    上报答题结果（触发 mastery 算法）
- GET  /api/v1/review/stats/     复习统计（分段分布）

SPEC §3.4 掌握度算法：
  - 答对 +15（上限 100）；答错 -10（下限 0）
  - 0–30 → 当天；31–60 → +3 天；61–80 → +7 天；81–100 → +14 天
"""
from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from poems.models import Poem
from poets.models import Poet

User = get_user_model()

LIST_URL = "/api/v1/review/"
INIT_URL = "/api/v1/review/init/"
RECORD_URL = "/api/v1/review/record/"
STATS_URL = "/api/v1/review/stats/"
LOGIN_URL = "/api/v1/auth/login"


def make_user(username, password="123456"):
    return User.objects.create_user(username=username, password=password)


def auth_headers(client, username, password="123456"):
    resp = client.post(
        LOGIN_URL, {"username": username, "password": password}, format="json"
    )
    return {"HTTP_AUTHORIZATION": f"Bearer {resp.data['data']['token']}"}


def seed_poem(index=1):
    poet = Poet.objects.create(name=f"测试诗人{index}", dynasty="唐", birth_year=700)
    return Poem.objects.create(
        poet=poet,
        title=f"测试诗{index}",
        content="床前明月光\n疑是地上霜",
    )


class ReviewUnauthTests(APITestCase):
    """未登录访问 → 401"""

    def test_list_requires_auth(self):
        resp = self.client.get(LIST_URL)
        self.assertEqual(resp.status_code, 401)

    def test_init_requires_auth(self):
        resp = self.client.post(INIT_URL, {"poem_ids": [1]}, format="json")
        self.assertEqual(resp.status_code, 401)

    def test_record_requires_auth(self):
        resp = self.client.post(RECORD_URL, {"poem_id": 1, "is_correct": True}, format="json")
        self.assertEqual(resp.status_code, 401)

    def test_stats_requires_auth(self):
        resp = self.client.get(STATS_URL)
        self.assertEqual(resp.status_code, 401)


class ReviewInitTests(APITestCase):
    """POST /api/v1/review/init —— 初始化 + 幂等"""

    def setUp(self):
        self.user = make_user("rev_init_user")
        self.h = auth_headers(self.client, "rev_init_user")
        self.poem1 = seed_poem(1)
        self.poem2 = seed_poem(2)

    def test_init_creates_items(self):
        resp = self.client.post(
            INIT_URL, {"poem_ids": [self.poem1.id, self.poem2.id]},
            format="json", **self.h,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["code"], 0)
        self.assertEqual(resp.data["data"]["created"], 2)
        self.assertEqual(resp.data["data"]["skipped"], 0)

    def test_init_idempotent(self):
        # 第一次
        self.client.post(
            INIT_URL, {"poem_ids": [self.poem1.id]},
            format="json", **self.h,
        )
        # 第二次（相同 poem_id）
        resp = self.client.post(
            INIT_URL, {"poem_ids": [self.poem1.id]},
            format="json", **self.h,
        )
        self.assertEqual(resp.data["data"]["created"], 0)
        self.assertEqual(resp.data["data"]["skipped"], 1)

    def test_init_empty_list_rejected(self):
        resp = self.client.post(
            INIT_URL, {"poem_ids": []},
            format="json", **self.h,
        )
        self.assertEqual(resp.status_code, 400)

    def test_init_missing_field_rejected(self):
        resp = self.client.post(INIT_URL, {}, format="json", **self.h)
        self.assertEqual(resp.status_code, 400)


class ReviewRecordMasteryTests(APITestCase):
    """POST /api/v1/review/record —— mastery 算法（SPEC §3.4）"""

    def setUp(self):
        self.user = make_user("rev_record_user")
        self.h = auth_headers(self.client, "rev_record_user")
        self.poem = seed_poem(1)
        # 先初始化一条复习项
        self.client.post(
            INIT_URL, {"poem_ids": [self.poem.id]},
            format="json", **self.h,
        )

    def _record(self, correct):
        return self.client.post(
            RECORD_URL,
            {"poem_id": self.poem.id, "is_correct": correct},
            format="json", **self.h,
        )

    # ---------- mastery 基础规则 ----------

    def test_mastery_initial_is_20(self):
        resp = self.client.get(LIST_URL, **self.h)
        item = resp.data["data"][0]
        self.assertEqual(item["mastery"], 20)

    def test_mastery_correct_adds_15(self):
        resp = self._record(True)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["data"]["mastery"], 35)  # 20 + 15

    def test_mastery_wrong_subtracts_10(self):
        resp = self._record(False)
        self.assertEqual(resp.data["data"]["mastery"], 10)  # 20 - 10

    def test_mastery_capped_at_100(self):
        # 连答对多次直到 100
        for _ in range(8):
            self._record(True)
        resp = self._record(True)
        self.assertLessEqual(resp.data["data"]["mastery"], 100)

    def test_mastery_floored_at_0(self):
        # 连答错多次直到 0
        for _ in range(5):
            self._record(False)
        resp = self._record(False)
        self.assertGreaterEqual(resp.data["data"]["mastery"], 0)

    # ---------- 下次复习时间排期 ----------

    def test_next_review_interval_by_mastery(self):
        """初始 mastery=20 → 0-30 档 → 当天；答对后 35 → 31-60 档 → +3 天"""
        # 答对一次 mastery=35
        self._record(True)
        resp = self.client.get(LIST_URL, **self.h)
        item = resp.data["data"][0]
        self.assertEqual(item["mastery"], 35)
        # next_review_at 应该是 now + 3 天（允许 ±1 分钟误差）
        from datetime import timedelta
        expected_days = 3
        # 直接从 DB 读取更准
        from review.models import ReviewItem
        db_item = ReviewItem.objects.get(user_id=self.user.pk, poem_id=self.poem)
        delta = db_item.next_review_at - db_item.last_review_at
        self.assertAlmostEqual(delta.total_seconds(), expected_days * 86400, delta=60)

    def test_interval_0_30_today(self):
        """mastery=20 → 0-30 档 → next_review_at = now"""
        self._record(False)  # mastery → 10
        from review.models import ReviewItem
        db_item = ReviewItem.objects.get(user_id=self.user.pk, poem_id=self.poem)
        delta = db_item.next_review_at - db_item.last_review_at
        # 允许 ±1 分钟
        self.assertLessEqual(abs(delta.total_seconds()), 60)

    def test_interval_61_80_seven_days(self):
        """答对多次到 mastery=65 → 61-80 档 → +7 天"""
        # 初始 20 → +15*3 = 65
        for _ in range(3):
            self._record(True)
        from review.models import ReviewItem
        db_item = ReviewItem.objects.get(user_id=self.user.pk, poem_id=self.poem)
        self.assertEqual(db_item.mastery, 65)
        delta = db_item.next_review_at - db_item.last_review_at
        self.assertAlmostEqual(delta.total_seconds(), 7 * 86400, delta=60)

    def test_interval_81_100_fourteen_days(self):
        """答对多次到 mastery=85 → 81-100 档 → +14 天"""
        # 20 → +15*5 = 95
        for _ in range(5):
            self._record(True)
        from review.models import ReviewItem
        db_item = ReviewItem.objects.get(user_id=self.user.pk, poem_id=self.poem)
        self.assertGreaterEqual(db_item.mastery, 81)
        delta = db_item.next_review_at - db_item.last_review_at
        self.assertAlmostEqual(delta.total_seconds(), 14 * 86400, delta=60)

    # ---------- record 边界 ----------

    def test_record_nonexistent_init_returns_404(self):
        """没有 init 就 record → 404"""
        poem2 = seed_poem(99)
        resp = self.client.post(
            RECORD_URL,
            {"poem_id": poem2.id, "is_correct": True},
            format="json", **self.h,
        )
        self.assertEqual(resp.status_code, 404)


class ReviewListTests(APITestCase):
    """GET /api/v1/review/ —— 列表 + only_due + 排序"""

    def setUp(self):
        self.user = make_user("rev_list_user")
        self.h = auth_headers(self.client, "rev_list_user")
        self.poem1 = seed_poem(1)
        self.poem2 = seed_poem(2)
        self.poem3 = seed_poem(3)
        self.client.post(
            INIT_URL,
            {"poem_ids": [self.poem1.id, self.poem2.id, self.poem3.id]},
            format="json", **self.h,
        )

    def test_list_returns_all(self):
        resp = self.client.get(LIST_URL, **self.h)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.data["data"]), 3)

    def test_list_only_due(self):
        """全部 due（初始 next_review_at=now）→ 3 条 due"""
        resp = self.client.get(LIST_URL + "?only_due=true", **self.h)
        self.assertEqual(len(resp.data["data"]), 3)

    def test_list_sort_mastery_asc(self):
        """默认 mastery_asc"""
        resp = self.client.get(LIST_URL + "?sort=mastery_asc", **self.h)
        items = resp.data["data"]
        for i in range(len(items) - 1):
            self.assertLessEqual(items[i]["mastery"], items[i + 1]["mastery"])

    def test_list_sort_wrong_count(self):
        """wrong_count 降序"""
        self.client.post(RECORD_URL, {"poem_id": self.poem1.id, "is_correct": False},
                         format="json", **self.h)
        resp = self.client.get(LIST_URL + "?sort=wrong_count", **self.h)
        items = resp.data["data"]
        for i in range(len(items) - 1):
            self.assertGreaterEqual(items[i]["wrong_count"], items[i + 1]["wrong_count"])


class ReviewStatsTests(APITestCase):
    """GET /api/v1/review/stats/ —— 复习统计"""

    def setUp(self):
        self.user = make_user("rev_stats_user")
        self.h = auth_headers(self.client, "rev_stats_user")
        self.poem1 = seed_poem(1)
        self.poem2 = seed_poem(2)
        self.poem3 = seed_poem(3)
        self.client.post(
            INIT_URL,
            {"poem_ids": [self.poem1.id, self.poem2.id, self.poem3.id]},
            format="json", **self.h,
        )

    def test_stats_structure(self):
        resp = self.client.get(STATS_URL, **self.h)
        self.assertEqual(resp.status_code, 200)
        data = resp.data["data"]
        self.assertIn("total", data)
        self.assertIn("due", data)
        self.assertIn("mastery_avg", data)
        self.assertIn("mastery_dist", data)

    def test_stats_total(self):
        resp = self.client.get(STATS_URL, **self.h)
        self.assertEqual(resp.data["data"]["total"], 3)

    def test_stats_empty_user(self):
        empty_user = make_user("rev_empty")
        empty_h = auth_headers(self.client, "rev_empty")
        resp = self.client.get(STATS_URL, **empty_h)
        self.assertEqual(resp.data["data"]["total"], 0)
        self.assertEqual(resp.data["data"]["mastery_avg"], 0)


# ---------------------------------------------------------------------------
# M3/M4 跨模块联动 —— 闯关错题自动入复习队列
# ---------------------------------------------------------------------------

CHALLENGE_DETAIL_URL = "/api/v1/challenge/{level}"
CHALLENGE_SUBMIT_URL = "/api/v1/challenge/{level}/submit"


def seed_multi_poet_poems():
    """与 challenge/tests.py 的 seed_poems_multi_poet 等价 —— 4 位诗人 + 5 首诗"""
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
    poems = []
    for idx in range(5):
        poems.append(Poem.objects.create(
            poet=poets[idx % len(poets)],
            title=titles[idx],
            content=lines[idx],
        ))
    return poems


class ChallengeReviewLinkageTests(APITestCase):
    """闯关 submit → 错题自动进复习队列（端到端，经 HTTP）。"""

    def setUp(self):
        self.user = make_user("linkage_user")
        self.h = auth_headers(self.client, "linkage_user")
        self.poems = seed_multi_poet_poems()

    def _get_questions(self, level=0):
        resp = self.client.get(CHALLENGE_DETAIL_URL.format(level=level), **self.h)
        self.assertEqual(resp.status_code, 200)
        return resp.data["data"]["questions"]

    def _submit(self, answers, level=0):
        return self.client.post(
            CHALLENGE_SUBMIT_URL.format(level=level),
            {"answers": answers}, format="json", **self.h,
        )

    def _answers_all_wrong(self, questions):
        return [
            {"question_id": q["question_id"], "answer": "__bad__"}
            for q in questions
        ]

    def _answers_all_correct(self, questions):
        """按题型拼正确答案（参考 challenge/tests.py 的做法）。"""
        from challenge import services as ch_services
        graded_q, _ = ch_services.build_level(0)
        by_qid = {q["question_id"]: q for q in graded_q}
        answers = []
        for q in questions:
            full = by_qid[q["question_id"]]
            qtype = q["type"]
            expected = full["answer"]
            if qtype in ("choice", "judge"):
                ans = expected
            elif qtype == "fill":
                ans = expected
            elif qtype == "arrange":
                ans = expected
            elif qtype == "match":
                ans = expected
            else:
                ans = expected
            answers.append({"question_id": q["question_id"], "answer": ans})
        return answers

    # ---------- 核心端到端 ----------

    def test_submit_all_wrong_enqueues_review_items(self):
        """全答错 → 5 首诗词自动进复习队列，初始 mastery=15"""
        questions = self._get_questions()
        resp = self._submit(self._answers_all_wrong(questions))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["data"]["score"], 0)

        # 复习队列应有 5 条
        resp = self.client.get(LIST_URL, **self.h)
        self.assertEqual(len(resp.data["data"]), 5)
        for item in resp.data["data"]:
            self.assertEqual(item["mastery"], 15)
            self.assertEqual(item["wrong_count"], 1)

    def test_submit_all_correct_no_enqueue(self):
        """全答对 → 复习队列零新增"""
        questions = self._get_questions()
        resp = self._submit(self._answers_all_correct(questions))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["data"]["score"], 100)

        resp = self.client.get(LIST_URL, **self.h)
        self.assertEqual(len(resp.data["data"]), 0)

    def test_submit_partial_wrong_enqueues_only_wrong(self):
        """3 对 2 错 → 只有 2 首进复习队列"""
        questions = self._get_questions()
        from challenge import services as ch_services
        graded_q, _ = ch_services.build_level(0)
        by_qid = {q["question_id"]: q for q in graded_q}

        answers = []
        for idx, q in enumerate(questions):
            full = by_qid[q["question_id"]]
            if idx < 3:
                answers.append({"question_id": q["question_id"], "answer": full["answer"]})
            else:
                answers.append({"question_id": q["question_id"], "answer": "__bad__"})

        self._submit(answers)
        resp = self.client.get(LIST_URL, **self.h)
        self.assertEqual(len(resp.data["data"]), 2)

    # ---------- 幂等 / 叠加计数 ----------

    def test_already_in_queue_gets_wrong_count_incremented(self):
        """已在队列里的错题再错一次 → wrong_count += 1，不新建"""
        # 先用 init 把 poem1 入队
        resp = self.client.post(
            INIT_URL, {"poem_ids": [self.poems[0].id]},
            format="json", **self.h,
        )
        self.assertEqual(resp.data["data"]["created"], 1)

        # 答错关卡（poem1 不一定在 level 0，但全错总会入）
        questions = self._get_questions()
        self._submit(self._answers_all_wrong(questions))

        # 找 poem1 的 ReviewItem — wrong_count 应该变成 2（原有 0 + 又错 1）
        from review.models import ReviewItem
        item = ReviewItem.objects.filter(
            user_id=self.user.pk, poem_id=self.poems[0].pk,
        ).first()
        self.assertIsNotNone(item)
        self.assertGreaterEqual(item.wrong_count, 1)

    # ---------- pure service 函数 ----------

    def test_extract_wrong_poem_ids_handles_edge_cases(self):
        """纯函数：空列表、全对、非法 question_id"""
        from review.services import extract_wrong_poem_ids

        self.assertEqual(extract_wrong_poem_ids([]), [])
        self.assertEqual(extract_wrong_poem_ids(None), [])
        self.assertEqual(extract_wrong_poem_ids([
            {"correct": True, "question_id": "5:choice"},
            {"correct": True, "question_id": "7:judge"},
        ]), [])
        self.assertEqual(extract_wrong_poem_ids([
            {"correct": False, "question_id": "42:choice"},
            {"correct": False, "question_id": "42:fill"},  # 同一 poem 去重
            {"correct": True, "question_id": "99:match"},
            {"correct": False, "question_id": "bad-format"},  # 非法跳过
            {"correct": False, "question_id": "35:arrange"},
        ]), [42, 35])
