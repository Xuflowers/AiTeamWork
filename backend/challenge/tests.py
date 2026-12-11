"""M3 闯关模式测试。

接缝（已与用户确认）：HTTP API 边界 —— 只通过 /api/v1/ 下的接口观察外部行为，
不 mock 数据库、不 mock 服务层，用真实 JWT 令牌鉴权（与 M1 一致）。

覆盖：
- 票 #24：关卡列表 GET /api/v1/levels
- 票 #25：出题 GET /api/v1/challenge/{levelIndex}
- 票 #26：提交判分 POST /api/v1/challenge/{levelIndex}/submit
  （判分用例仅用 services.build_level 构造**正确答案输入**，断言仍全部落在
  HTTP 响应与数据库记录上，不直接调用判分函数。）
- 票 #27：我的闯关成绩 GET /api/v1/challenge/records，以及关卡列表成绩回填
"""
from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from poems.models import Poem
from poets.models import Poet

from .models import ChallengeRecord

User = get_user_model()

LEVELS_URL = "/api/v1/levels"
DETAIL_URL = "/api/v1/challenge/{level}"
SUBMIT_URL = "/api/v1/challenge/{level}/submit"
RECORDS_URL = "/api/v1/challenge/records"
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


class ChallengeSubmitTests(APITestCase):
    """POST /api/v1/challenge/{levelIndex}/submit —— 提交判分（接口 #11）

    答案由服务端按同一随机种子重建题目后判定，客户端只回传题目标识与作答。
    """

    def setUp(self):
        self.user = make_user("tester")
        self.headers = auth_headers(self.client, "tester")
        seed_poems_multi_poet()

    def _detail(self):
        return self.client.get(DETAIL_URL.format(level=0), **self.headers)

    def _answers_all_correct(self):
        """借服务层重建题目，构造全对作答。"""
        from . import services

        questions, error = services.build_level(0)
        self.assertIsNone(error)
        return [
            {"question_id": question["question_id"], "answer": question["answer"]}
            for question in questions
        ]

    def _submit(self, answers, level=0):
        url = SUBMIT_URL.format(level=level)
        return self.client.post(url, {"answers": answers}, format="json", **self.headers)

    def test_all_correct_scores_full_marks_and_passes(self):
        """全对 → 100 分，通关。"""
        resp = self._submit(self._answers_all_correct())

        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["code"], 0)
        data = resp.data["data"]
        self.assertEqual(data["score"], 100)
        self.assertEqual(data["max_score"], 100)
        self.assertEqual(data["pass_score"], 60)
        self.assertTrue(data["passed"])
        self.assertEqual(data["correct_count"], 5)

    def test_all_wrong_scores_zero_and_fails(self):
        """全错 → 0 分，不通关。"""
        questions = self._detail().data["data"]["questions"]
        answers = [
            {"question_id": question["question_id"], "answer": "__definitely_wrong__"}
            for question in questions
        ]

        data = self._submit(answers).data["data"]

        self.assertEqual(data["score"], 0)
        self.assertFalse(data["passed"])
        self.assertEqual(data["correct_count"], 0)

    def test_exactly_sixty_points_passes(self):
        """答对 3 题恰好 60 分 → 通关（边界）。"""
        correct = self._answers_all_correct()
        questions = self._detail().data["data"]["questions"]

        answers = []
        for index, question in enumerate(questions):
            if index < 3:
                answers.append({
                    "question_id": question["question_id"],
                    "answer": correct[index]["answer"],
                })
            else:
                answers.append({
                    "question_id": question["question_id"],
                    "answer": "__wrong__",
                })

        data = self._submit(answers).data["data"]

        self.assertEqual(data["score"], 60)
        self.assertTrue(data["passed"], "60 分应判定通关")

    def test_two_correct_scores_forty_and_does_not_pass(self):
        """答对 2 题得 40 分，低于通关线，不通关。"""
        correct = self._answers_all_correct()
        questions = self._detail().data["data"]["questions"]

        answers = []
        for index, question in enumerate(questions):
            if index < 2:
                answers.append({
                    "question_id": question["question_id"],
                    "answer": correct[index]["answer"],
                })
            else:
                answers.append({
                    "question_id": question["question_id"],
                    "answer": "__wrong__",
                })

        data = self._submit(answers).data["data"]

        self.assertEqual(data["score"], 40)
        self.assertFalse(data["passed"])

    def test_response_carries_per_question_details(self):
        """逐题明细含题目标识、题型、题干、我的答案、正确答案、对错、解析、得分。"""
        data = self._submit(self._answers_all_correct()).data["data"]

        self.assertEqual(len(data["details"]), 5)
        for detail in data["details"]:
            self.assertTrue(detail["question_id"])
            self.assertIn(detail["type"], QUESTION_TYPES)
            self.assertTrue(detail["stem"])
            self.assertIn("your_answer", detail)
            self.assertIsNotNone(detail["correct_answer"])
            self.assertTrue(detail["correct"])
            self.assertTrue(detail["analysis"])
            self.assertEqual(detail["points"], 20)

    def test_details_carry_poem_id_for_ai_explain(self):
        """逐题明细必须带 poem_id —— 结果页要按题调 #26 AI 讲解。

        不让前端从 question_id 反解：那个格式对前端不透明（SPEC §4.2 #10）。
        """
        data = self._submit(self._answers_all_correct()).data["data"]

        for detail in data["details"]:
            self.assertIn("poem_id", detail)
            self.assertIsInstance(detail["poem_id"], int)
            self.assertGreaterEqual(detail["poem_id"], 1)

    def test_poem_id_matches_question_id_poem_part(self):
        """poem_id 与 question_id 里的诗词标识一致（服务端同源，不会串）。"""
        data = self._submit(self._answers_all_correct()).data["data"]

        for detail in data["details"]:
            expected = int(detail["question_id"].split(":", 1)[0])
            self.assertEqual(detail["poem_id"], expected)

    def test_wrong_answer_exposes_correct_answer_and_analysis(self):
        """答错的题必须同时返回正确答案与解析，二者都不为空。"""
        questions = self._detail().data["data"]["questions"]
        answers = [
            {"question_id": question["question_id"], "answer": "__wrong__"}
            for question in questions
        ]

        details = self._submit(answers).data["data"]["details"]

        for detail in details:
            self.assertFalse(detail["correct"])
            self.assertTrue(detail["correct_answer"])
            self.assertTrue(detail["analysis"])
            self.assertEqual(detail["points"], 0)

    def test_only_best_score_is_kept(self):
        """先得满分再答 20 分，记录仍是满分，「最高分被更新」为假。"""
        self._submit(self._answers_all_correct())

        correct = self._answers_all_correct()
        questions = self._detail().data["data"]["questions"]
        worse = [
            {
                "question_id": question["question_id"],
                "answer": correct[index]["answer"] if index == 0 else "__wrong__",
            }
            for index, question in enumerate(questions)
        ]
        data = self._submit(worse).data["data"]

        self.assertEqual(data["score"], 20)
        self.assertEqual(data["best_score"], 100)
        self.assertFalse(data["best_updated"])

        record = ChallengeRecord.objects.get(user_id=self.user.pk, level_index=0)
        self.assertEqual(record.score, 100)
        self.assertTrue(record.passed)

    def test_better_score_overwrites_record(self):
        """先得 20 分再得满分，记录更新为满分，「最高分被更新」为真。"""
        correct = self._answers_all_correct()
        questions = self._detail().data["data"]["questions"]
        worse = [
            {
                "question_id": question["question_id"],
                "answer": correct[index]["answer"] if index == 0 else "__wrong__",
            }
            for index, question in enumerate(questions)
        ]
        self._submit(worse)

        data = self._submit(correct).data["data"]

        self.assertTrue(data["best_updated"])
        self.assertEqual(data["best_score"], 100)

        record = ChallengeRecord.objects.get(user_id=self.user.pk, level_index=0)
        self.assertEqual(record.score, 100)
        self.assertTrue(record.passed)

    def test_equal_score_does_not_overwrite(self):
        """新成绩等于历史最高分时不覆盖记录，best_updated 为假（SPEC「低于或等于」）。"""
        full = self._answers_all_correct()
        self._submit(full)

        data = self._submit(full).data["data"]

        self.assertEqual(data["score"], 100)
        self.assertEqual(data["best_score"], 100)
        self.assertFalse(data["best_updated"], "等于最高分不应标记为更新")

    def test_first_attempt_creates_record(self):
        """首次通关创建记录，「最高分被更新」为真。"""
        self._submit(self._answers_all_correct())

        record = ChallengeRecord.objects.get(user_id=self.user.pk, level_index=0)
        self.assertEqual(record.score, 100)
        self.assertEqual(record.max_score, 100)
        self.assertTrue(record.passed)

    def test_empty_answers_returns_40001(self):
        """作答列表为空 → 400 与 40001。"""
        resp = self._submit([])

        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.data["code"], 40001)

    def test_missing_question_id_returns_40001(self):
        """某项缺少题目标识 → 400 与 40001。"""
        resp = self._submit([{"answer": "A"}])

        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.data["code"], 40001)

    def test_missing_answer_returns_40001(self):
        """某项缺少作答 → 400 与 40001。"""
        questions = self._detail().data["data"]["questions"]
        resp = self._submit([{"question_id": questions[0]["question_id"]}])

        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.data["code"], 40001)

    def test_out_of_range_level_returns_40401(self):
        """关卡越界 → 404 与 40401。"""
        resp = self._submit([], level=99)

        self.assertEqual(resp.status_code, 404)
        self.assertEqual(resp.data["code"], 40401)

    def test_requires_authentication(self):
        """未登录 → 401 与 40101。"""
        resp = self.client.post(
            SUBMIT_URL.format(level=0), {"answers": []}, format="json",
        )

        self.assertEqual(resp.status_code, 401)
        self.assertEqual(resp.data["code"], 40101)

    def test_fill_answer_tolerates_punctuation_and_spaces(self):
        """填空题答案带中英文标点或多余空白仍判对。"""
        from . import services

        questions, _ = services.build_level(0)
        fill = next(q for q in questions if q["type"] == "fill")
        correct = fill["answer"]
        messy = "  " + "，".join(correct) + "。 "

        answers = [
            {
                "question_id": question["question_id"],
                "answer": messy if question["type"] == "fill" else question["answer"],
            }
            for question in questions
        ]

        data = self._submit(answers).data["data"]
        detail = next(d for d in data["details"] if d["type"] == "fill")

        self.assertTrue(detail["correct"], f"标点容错失败：{messy!r} vs {correct!r}")

    def test_arrange_answer_tolerates_punctuation_and_spaces(self):
        """排序题答案带空白与标点仍判对。"""
        from . import services

        questions, _ = services.build_level(0)
        arrange = next(q for q in questions if q["type"] == "arrange")
        messy = ["  " + line + "，" for line in arrange["answer"]]

        answers = [
            {
                "question_id": question["question_id"],
                "answer": messy if question["type"] == "arrange" else question["answer"],
            }
            for question in questions
        ]

        data = self._submit(answers).data["data"]
        detail = next(d for d in details_of(data) if d["type"] == "arrange")

        self.assertTrue(detail["correct"])

    def test_choice_answer_ignores_case_and_spaces(self):
        """选择题答案忽略大小写与首尾空白。"""
        from . import services

        questions, _ = services.build_level(0)
        choice = next(q for q in questions if q["type"] == "choice")

        answers = [
            {
                "question_id": question["question_id"],
                "answer": (" " + question["answer"].lower() + " ")
                if question["type"] == "choice" else question["answer"],
            }
            for question in questions
        ]

        data = self._submit(answers).data["data"]
        detail = next(d for d in data["details"] if d["type"] == "choice")

        self.assertTrue(detail["correct"])


def details_of(data):
    """测试辅助：取响应中的逐题明细。"""
    return data["details"]


class ChallengeRecordsTests(APITestCase):
    """GET /api/v1/challenge/records —— 我的闯关成绩（接口 #12）"""

    def setUp(self):
        self.user = make_user("tester")
        self.headers = auth_headers(self.client, "tester")
        seed_poems_multi_poet()

    def test_empty_records_returns_zeroed_summary(self):
        """无任何记录时返回空数组、总数 0、最高分 0，接口正常响应。"""
        resp = self.client.get(RECORDS_URL, **self.headers)

        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["code"], 0)
        data = resp.data["data"]
        self.assertEqual(data["list"], [])
        self.assertEqual(data["total"], 0)
        self.assertEqual(data["passed_count"], 0)
        self.assertEqual(data["best_score"], 0)

    def test_record_entry_fields(self):
        """记录条目含关卡序号、分数、满分、是否通关、创建与更新时间。"""
        ChallengeRecord.objects.create(
            user_id=self.user.pk, level_index=0, score=80, max_score=100, passed=True,
        )

        records = self.client.get(RECORDS_URL, **self.headers).data["data"]["list"]

        self.assertEqual(len(records), 1)
        record = records[0]
        self.assertEqual(record["level_index"], 0)
        self.assertEqual(record["score"], 80)
        self.assertEqual(record["max_score"], 100)
        self.assertTrue(record["passed"])
        self.assertIsNotNone(record["created_at"])
        self.assertIsNotNone(record["updated_at"])

    def test_summary_counts_passed_and_best(self):
        """汇总返回总记录数、已通关数与最高分。"""
        ChallengeRecord.objects.create(
            user_id=self.user.pk, level_index=0, score=100, max_score=100, passed=True,
        )
        ChallengeRecord.objects.create(
            user_id=self.user.pk, level_index=1, score=40, max_score=100, passed=False,
        )

        data = self.client.get(RECORDS_URL, **self.headers).data["data"]

        self.assertEqual(data["total"], 2)
        self.assertEqual(data["passed_count"], 1)
        self.assertEqual(data["best_score"], 100)

    def test_records_sorted_by_level_index(self):
        """记录按关卡序号升序排列，与创建顺序无关。"""
        for level_index in (2, 0, 1):
            ChallengeRecord.objects.create(
                user_id=self.user.pk,
                level_index=level_index,
                score=60,
                max_score=100,
                passed=True,
            )

        records = self.client.get(RECORDS_URL, **self.headers).data["data"]["list"]

        self.assertEqual([record["level_index"] for record in records], [0, 1, 2])

    def test_only_current_user_records_are_returned(self):
        """只返回当前登录用户的记录，另一用户的记录不可见。"""
        other = make_user("other")
        ChallengeRecord.objects.create(
            user_id=other.pk, level_index=0, score=100, max_score=100, passed=True,
        )
        ChallengeRecord.objects.create(
            user_id=self.user.pk, level_index=1, score=20, max_score=100, passed=False,
        )

        data = self.client.get(RECORDS_URL, **self.headers).data["data"]

        self.assertEqual(data["total"], 1)
        self.assertEqual([record["level_index"] for record in data["list"]], [1])

    def test_passed_is_derived_from_score_not_stored_flag(self):
        """成绩接口的通关状态由分数推导，与关卡列表口径一致。"""
        ChallengeRecord.objects.create(
            user_id=self.user.pk, level_index=0, score=80, max_score=100, passed=False,
        )

        record = self.client.get(RECORDS_URL, **self.headers).data["data"]["list"][0]

        self.assertEqual(record["score"], 80)
        self.assertTrue(record["passed"], "分数 80 已达通关线，passed 应为真")

    def test_requires_authentication(self):
        """未登录 → 401 与错误码 40101。"""
        resp = self.client.get(RECORDS_URL)

        self.assertEqual(resp.status_code, 401)
        self.assertEqual(resp.data["code"], 40101)


class LevelListBestScoreTests(APITestCase):
    """关卡列表回填真实最高分与通关状态（票 #27 的 #9 部分）"""

    def setUp(self):
        self.user = make_user("tester")
        self.headers = auth_headers(self.client, "tester")
        seed_poems_multi_poet()

    def test_attempted_but_failed_level_is_distinguishable(self):
        """挑战过但未通关的关卡：attempted 为真、passed 为假，可与未挑战关卡区分。"""
        ChallengeRecord.objects.create(
            user_id=self.user.pk, level_index=0, score=40, max_score=100, passed=False,
        )

        first = self.client.get(LEVELS_URL, **self.headers).data["data"]["list"][0]

        self.assertTrue(first["attempted"])
        self.assertFalse(first["passed"])
        self.assertEqual(first["best_score"], 40)



class LevelGenerationRobustnessTests(APITestCase):
    """题库不完整时仍能出题（#39）。

    现实数据的三个缺口：部分诗词无作者、部分正文不足 3 行、部分极短。
    关卡不应因此整关崩掉——素材不足的题型降级为其他题型，凑满 5 题。
    """

    def setUp(self):
        self.user = make_user("tester")
        self.headers = auth_headers(self.client, "tester")

    def _seed_imperfect_library(self):
        """造一批「不完美」的诗词：无作者、短正文、长短混杂。"""
        poets = [
            Poet.objects.create(name="李白", dynasty="唐"),
            Poet.objects.create(name="杜甫", dynasty="唐"),
            Poet.objects.create(name="王维", dynasty="唐"),
            Poet.objects.create(name="白居易", dynasty="唐"),
        ]
        long_lines = "床前明月光\n疑是地上霜\n举头望明月\n低头思故乡"
        # 20 首完整（有作者、4 行）
        for index in range(20):
            Poem.objects.create(
                poet=poets[index % len(poets)],
                title=f"完整诗{index}",
                content=long_lines,
            )
        # 10 首无作者（match 题素材不足）
        for index in range(10):
            Poem.objects.create(
                poet=None, title=f"无主诗{index}", content=long_lines,
            )
        # 10 首正文过短（arrange 需 3 行，fill 需 4 字）
        for index in range(10):
            Poem.objects.create(
                poet=poets[index % len(poets)],
                title=f"短诗{index}",
                content="短句",
            )

    def _detail(self, level=0):
        return self.client.get(DETAIL_URL.format(level=level), **self.headers)

    def test_every_level_generates_five_questions_with_imperfect_data(self):
        """题库含无作者与短正文时，每一关都能出满 5 题。"""
        self._seed_imperfect_library()
        total = self.client.get(LEVELS_URL, **self.headers).data["data"]["total"]
        self.assertGreater(total, 0)

        for level in range(total):
            resp = self._detail(level)
            self.assertEqual(
                resp.status_code, 200,
                f"第 {level + 1} 关出题失败：{resp.data}",
            )
            self.assertEqual(
                len(resp.data["data"]["questions"]), 5,
                f"第 {level + 1} 关题数不足",
            )

    def test_degraded_level_has_unique_types_and_no_duplicate_questions(self):
        """降级出题时题型不重复、题目不重复。"""
        self._seed_imperfect_library()

        for level in range(self.client.get(LEVELS_URL, **self.headers).data["data"]["total"]):
            questions = self._detail(level).data["data"]["questions"]
            types = [question["type"] for question in questions]
            self.assertEqual(len(types), len(set(types)), f"第 {level + 1} 关题型重复：{types}")

            ids = [question["question_id"] for question in questions]
            self.assertEqual(len(ids), len(set(ids)), f"第 {level + 1} 关题目重复：{ids}")

    def test_level_is_still_reproducible_with_imperfect_data(self):
        """降级逻辑本身是确定性的：同一关两次请求结果一致。"""
        self._seed_imperfect_library()

        first = [q["question_id"] for q in self._detail(0).data["data"]["questions"]]
        second = [q["question_id"] for q in self._detail(0).data["data"]["questions"]]

        self.assertEqual(first, second)

    def test_answers_still_hidden_when_degraded(self):
        """降级出题仍不下发答案与解析。"""
        self._seed_imperfect_library()

        for question in self._detail(0).data["data"]["questions"]:
            self.assertNotIn("answer", question)
            self.assertNotIn("analysis", question)

    def test_submit_still_grades_when_degraded(self):
        """降级关卡仍可正常提交判分。"""
        self._seed_imperfect_library()

        questions = self._detail(0).data["data"]["questions"]
        answers = [
            {"question_id": question["question_id"], "answer": "__wrong__"}
            for question in questions
        ]
        resp = self.client.post(
            SUBMIT_URL.format(level=0), {"answers": answers}, format="json", **self.headers,
        )

        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["data"]["score"], 0)
        self.assertEqual(len(resp.data["data"]["details"]), 5)

    def test_only_short_poems_still_starts_with_an_error_not_crash(self):
        """极端情况：全部诗词正文都不足 3 行，应返回明确错误而非 500。"""
        poet = Poet.objects.create(name="李白", dynasty="唐")
        for index in range(10):
            Poem.objects.create(poet=poet, title=f"短诗{index}", content="短句")

        resp = self._detail(0)

        self.assertIn(resp.status_code, (404,), "素材完全不足时应返回 404 而非 500")
        self.assertEqual(resp.data["code"], 40401)
