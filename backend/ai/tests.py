from django.test import TestCase

# Create your tests here.
"""#25 自然语言搜诗测试（willow-yo / T1.2）

接缝（与用户确认）：HTTP API 边界 + 纯函数层

1. **HTTP API 边界** —— `POST /api/v1/ai/search`，断言状态码、响应体结构与数据。
2. **纯函数层** —— `parse_ai_response()` 与 `build_queryset()` 是安全红线的
   承载体（白名单、类型校验、禁拼 SQL），用单元测试直接钉住行为，
   比通过接口间接覆盖更能定位问题。

AI 调用一律 mock：测试不依赖外网与 API Key。
"""
from unittest.mock import patch

from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from poems.models import Poem
from poets.models import Poet

from . import search

User = get_user_model()

SEARCH_URL = "/api/v1/search"   # 实际挂载在 /api/v1/ 下（见 issue #47 讨论）
LOGIN_URL = "/api/v1/auth/login"


def make_user(username, password="123456"):
    return User.objects.create_user(username=username, password=password)


def auth_headers(client, username, password="123456"):
    resp = client.post(
        LOGIN_URL, {"username": username, "password": password}, format="json"
    )
    return {"HTTP_AUTHORIZATION": f"Bearer {resp.data['data']['token']}"}


def seed_library():
    """造一批可用于检索的诗词：唐/宋两个朝代、三位诗人、带标签。"""
    li = Poet.objects.create(name="李白", dynasty="唐")
    du = Poet.objects.create(name="杜甫", dynasty="唐")
    su = Poet.objects.create(name="苏轼", dynasty="宋")

    Poem.objects.create(
        poet=li, title="静夜思", dynasty="唐",
        content="床前明月光\n疑是地上霜\n举头望明月\n低头思故乡",
        tags=["思乡"],
    )
    Poem.objects.create(
        poet=li, title="赠汪伦", dynasty="唐",
        content="李白乘舟将欲行\n忽闻岸上踏歌声\n桃花潭水深千尺\n不及汪伦送我情",
        tags=["送别"],
    )
    Poem.objects.create(
        poet=du, title="春望", dynasty="唐",
        content="国破山河在\n城春草木深\n感时花溅泪\n恨别鸟惊心",
        tags=["忧国"],
    )
    Poem.objects.create(
        poet=su, title="水调歌头", dynasty="宋",
        content="明月几时有\n把酒问青天\n不知天上宫阙\n今夕是何年",
        tags=["思乡", "中秋"],
    )


# ---------------------------------------------------------------------------
# 一、纯函数层：parse_ai_response —— 白名单与类型校验
# ---------------------------------------------------------------------------

class ParseAiResponseTests(APITestCase):
    """AI 输出 → 白名单过滤后的 dict"""

    def test_keeps_only_whitelisted_fields(self):
        """白名单外的字段一律丢弃。"""
        raw = '{"dynasty": "唐", "evil": "1; DROP TABLE poems", "sql": "SELECT *"}'

        parsed = search.parse_ai_response(raw)

        self.assertEqual(parsed, {"dynasty": "唐"})
        self.assertNotIn("evil", parsed)
        self.assertNotIn("sql", parsed)

    def test_extracts_json_from_code_fence(self):
        """AI 常用 ```json 围栏包裹，仍要能解析。"""
        raw = '```json\n{"poet_name": "李白"}\n```'

        parsed = search.parse_ai_response(raw)

        self.assertEqual(parsed, {"poet_name": "李白"})

    def test_extracts_json_from_chatty_reply(self):
        """AI 前后带解释文字时，抠出 JSON 对象。"""
        raw = '好的，我理解为：{"dynasty": "宋"} 以上是检索条件。'

        parsed = search.parse_ai_response(raw)

        self.assertEqual(parsed, {"dynasty": "宋"})

    def test_invalid_json_returns_empty_dict(self):
        """非 JSON 回复 → 空 dict，不抛异常。"""
        self.assertEqual(search.parse_ai_response("抱歉，我不明白"), {})
        self.assertEqual(search.parse_ai_response("{not valid json}"), {})
        self.assertEqual(search.parse_ai_response(None), {})
        self.assertEqual(search.parse_ai_response(""), {})

    def test_json_array_is_rejected(self):
        """AI 输出数组而非对象 → 空 dict。"""
        self.assertEqual(search.parse_ai_response('[{"dynasty": "唐"}]'), {})

    def test_tags_must_be_array(self):
        """tags 不是数组时丢弃该字段，不报错。"""
        self.assertEqual(search.parse_ai_response('{"tags": "送别"}'), {})
        self.assertEqual(search.parse_ai_response('{"tags": 123}'), {})
        self.assertEqual(search.parse_ai_response('{"tags": ["送别"]}'), {"tags": ["送别"]})

    def test_tags_filters_non_string_entries(self):
        """tags 数组里的非字符串元素被剔除。"""
        parsed = search.parse_ai_response('{"tags": ["送别", 123, null, ""]}')

        self.assertEqual(parsed, {"tags": ["送别"]})

    def test_dynasty_normalizes_alias(self):
        """唐代/唐朝 归一到 唐。"""
        self.assertEqual(search.parse_ai_response('{"dynasty": "唐代"}'), {"dynasty": "唐"})
        self.assertEqual(search.parse_ai_response('{"dynasty": "唐朝"}'), {"dynasty": "唐"})

    def test_empty_or_non_string_values_dropped(self):
        """空串、纯空白、非字符串 → 该字段丢弃。"""
        self.assertEqual(search.parse_ai_response('{"poet_name": "   "}'), {})
        self.assertEqual(search.parse_ai_response('{"poet_name": 123}'), {})
        self.assertEqual(search.parse_ai_response('{"poet_name": null}'), {})

    def test_overlong_value_dropped(self):
        """超长值（>50 字符）丢弃，避免把整段文本当关键词。"""
        long_value = "唐" * 60

        parsed = search.parse_ai_response('{"keyword": "%s"}' % long_value)

        self.assertEqual(parsed, {})

    def test_tags_capped(self):
        """标签数量上限 5 个。"""
        raw = '{"tags": ["a","b","c","d","e","f","g"]}'

        parsed = search.parse_ai_response(raw)

        self.assertEqual(len(parsed["tags"]), 5)


# ---------------------------------------------------------------------------
# 二、纯函数层：build_queryset —— ORM 过滤正确性
# ---------------------------------------------------------------------------

class BuildQuerysetTests(APITestCase):
    """过滤条件 → queryset 的实际筛选效果"""

    def setUp(self):
        seed_library()

    def test_filter_by_dynasty(self):
        qs = search.build_queryset({"dynasty": "宋"})

        self.assertEqual(qs.count(), 1)
        self.assertEqual(qs.first().title, "水调歌头")

    def test_filter_by_poet_name_fuzzy(self):
        qs = search.build_queryset({"poet_name": "李"})

        self.assertEqual(qs.count(), 2)
        self.assertTrue(all(p.poet.name == "李白" for p in qs))

    def test_filter_by_tags(self):
        qs = search.build_queryset({"tags": ["思乡"]})

        self.assertEqual(qs.count(), 2)

    def test_filter_by_multiple_tags_is_and(self):
        """多个标签取交集。"""
        qs = search.build_queryset({"tags": ["思乡", "中秋"]})

        self.assertEqual(qs.count(), 1)
        self.assertEqual(qs.first().title, "水调歌头")

    def test_filter_by_title_keyword(self):
        qs = search.build_queryset({"title_keyword": "夜"})

        self.assertEqual(qs.count(), 1)
        self.assertEqual(qs.first().title, "静夜思")

    def test_filter_by_keyword_searches_title_and_content(self):
        """keyword 同时命中标题与正文。"""
        # 「明月」出现在静夜思正文、水调歌头正文
        qs = search.build_queryset({"keyword": "明月"})

        self.assertEqual(qs.count(), 2)

    def test_combined_conditions_are_and(self):
        qs = search.build_queryset({"dynasty": "唐", "poet_name": "李白"})

        self.assertEqual(qs.count(), 2)

    def test_empty_conditions_return_all(self):
        """空条件 = 不加筛选。"""
        self.assertEqual(search.build_queryset({}).count(), 4)

    def test_sql_injection_string_is_treated_as_literal(self):
        """注入串被当作普通字符串，不会破坏查询。"""
        qs = search.build_queryset({"keyword": "'; DROP TABLE poems; --"})

        self.assertEqual(qs.count(), 0)
        # 表还在
        self.assertEqual(Poem.objects.count(), 4)


# ---------------------------------------------------------------------------
# 三、HTTP API 边界：#25 POST /api/v1/ai/search
# ---------------------------------------------------------------------------

class AiSearchApiTests(APITestCase):
    """HTTP 层：鉴权、降级、响应结构"""

    def setUp(self):
        self.user = make_user("tester")
        self.headers = auth_headers(self.client, "tester")
        seed_library()

    def _search(self, payload, headers=None):
        return self.client.post(
            SEARCH_URL, payload, format="json", **(headers or self.headers)
        )

    def test_requires_authentication(self):
        """未登录 → 401 与 40101。"""
        resp = self.client.post(SEARCH_URL, {"query": "李白"}, format="json")

        self.assertEqual(resp.status_code, 401)
        self.assertEqual(resp.data["code"], 40101)

    def test_missing_query_returns_40001(self):
        """query 缺失 → 400 与 40001。"""
        resp = self._search({})

        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.data["code"], 40001)

    def test_blank_query_returns_40001(self):
        """query 为空白 → 400 与 40001。"""
        resp = self._search({"query": "   "})

        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.data["code"], 40001)

    def test_ai_unavailable_returns_50301(self):
        """AI 不可用 → 503 与 50301，不回退成关键字直搜。"""
        with patch("ai.client.call_llm", return_value=None):
            resp = self._search({"query": "李白写的送别诗"})

        self.assertEqual(resp.status_code, 503)
        self.assertEqual(resp.data["code"], 50301)
        self.assertIsNone(resp.data["data"])

    def test_success_returns_list_total_and_parsed(self):
        """成功：返回 list/total/parsed，parsed 只含白名单字段。"""
        with patch("ai.client.call_llm", return_value='{"poet_name": "李白"}'):
            resp = self._search({"query": "李白的诗"})

        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["code"], 0)
        data = resp.data["data"]
        self.assertEqual(data["total"], 2)
        self.assertEqual(len(data["list"]), 2)
        self.assertEqual(data["parsed"], {"poet_name": "李白"})

    def test_list_items_match_poem_list_fields(self):
        """列表项字段与 #4 列表项一致（含 content_preview）。"""
        with patch("ai.client.call_llm", return_value='{"dynasty": "宋"}'):
            resp = self._search({"query": "宋词"})

        item = resp.data["data"]["list"][0]
        for field in ("id", "title", "poet_name", "dynasty", "tags", "content_preview"):
            self.assertIn(field, item)

    def test_unrecognized_fields_are_dropped_in_echo(self):
        """AI 乱输出额外字段，parsed 回显里不应出现。"""
        with patch("ai.client.call_llm", return_value='{"dynasty": "唐", "sql": "x"}'):
            resp = self._search({"query": "唐诗"})

        self.assertNotIn("sql", resp.data["data"]["parsed"])

    def test_empty_parsed_returns_all_poems(self):
        """AI 没解析出条件时，等于不加筛选（返回全部）。"""
        with patch("ai.client.call_llm", return_value='{}'):
            resp = self._search({"query": "随便看看"})

        self.assertEqual(resp.data["data"]["total"], 4)
        self.assertEqual(resp.data["data"]["parsed"], {})

    def test_no_match_returns_empty_list(self):
        """条件无命中 → 空列表，total 0。"""
        with patch("ai.client.call_llm", return_value='{"poet_name": "不存在的诗人"}'):
            resp = self._search({"query": "xxx"})

        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["data"]["total"], 0)
        self.assertEqual(resp.data["data"]["list"], [])

    def test_pagination(self):
        """page/size 生效。"""
        with patch("ai.client.call_llm", return_value='{"dynasty": "唐"}'):
            resp = self._search({"query": "唐诗", "page": 1, "size": 2})

        data = resp.data["data"]
        self.assertEqual(data["total"], 3)
        self.assertEqual(len(data["list"]), 2)
        self.assertEqual(data["page"], 1)
        self.assertEqual(data["size"], 2)

    def test_size_capped_at_100(self):
        """size 超过 100 时按 100 处理。"""
        with patch("ai.client.call_llm", return_value='{}'):
            resp = self._search({"query": "全部", "size": 500})

        self.assertEqual(resp.data["data"]["size"], 100)

    def test_invalid_page_falls_back_to_first(self):
        """page 非正整数时回落默认值，不报错。"""
        with patch("ai.client.call_llm", return_value='{}'):
            resp = self._search({"query": "全部", "page": "abc"})

        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["data"]["page"], 1)
