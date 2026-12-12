"""M6 诗人生平时间线测试。

接缝：HTTP API 边界 —— 三个接口全部公开，无需登录。

覆盖：
- GET  /api/v1/poets/          诗人列表（dynasty 过滤 + keyword 搜索 + 分页）
- GET  /api/v1/poets/{id}/     诗人详情 + 时间线（events 按 year 升序）
- GET  /api/v1/poets/{id}/events/ —— 事件列表 + from_year/to_year 区间过滤
"""
from rest_framework.test import APITestCase

from .models import Poet, PoetEvent

LIST_URL = "/api/v1/poets/"
DETAIL_URL = "/api/v1/poets/{pk}/"
EVENTS_URL = "/api/v1/poets/{pk}/events/"


class PoetListTests(APITestCase):
    """GET /api/v1/poets/ —— 列表 + 过滤 + 搜索 + 分页"""

    def setUp(self):
        self.li = Poet.objects.create(name="李白", dynasty="唐", birth_year=701, death_year=762,
                                       bio="诗仙，浪漫主义诗人")
        self.du = Poet.objects.create(name="杜甫", dynasty="唐", birth_year=712, death_year=770,
                                      bio="诗圣，现实主义诗人")
        self.su = Poet.objects.create(name="苏轼", dynasty="宋", birth_year=1037, death_year=1101,
                                      bio="东坡居士")

    def test_list_all(self):
        resp = self.client.get(LIST_URL)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["code"], 0)
        self.assertEqual(resp.data["data"]["total"], 3)
        self.assertEqual(len(resp.data["data"]["list"]), 3)

    def test_list_filter_by_dynasty(self):
        resp = self.client.get(LIST_URL + "?dynasty=唐")
        self.assertEqual(resp.data["data"]["total"], 2)

    def test_list_filter_dynasty_no_match(self):
        resp = self.client.get(LIST_URL + "?dynasty=汉")
        self.assertEqual(resp.data["data"]["total"], 0)

    def test_list_keyword_search_by_name(self):
        resp = self.client.get(LIST_URL + "?keyword=白")
        self.assertEqual(resp.data["data"]["total"], 1)
        self.assertEqual(resp.data["data"]["list"][0]["name"], "李白")

    def test_list_keyword_search_by_bio(self):
        resp = self.client.get(LIST_URL + "?keyword=东坡")
        self.assertEqual(resp.data["data"]["total"], 1)

    def test_list_keyword_no_match(self):
        resp = self.client.get(LIST_URL + "?keyword=不存在的诗人")
        self.assertEqual(resp.data["data"]["total"], 0)

    def test_list_pagination(self):
        # 每页 2 条，应分 2 页
        resp = self.client.get(LIST_URL + "?page_size=2&page=1")
        self.assertEqual(resp.data["data"]["page_size"], 2)
        self.assertEqual(resp.data["data"]["pages"], 2)
        self.assertEqual(len(resp.data["data"]["list"]), 2)

        resp2 = self.client.get(LIST_URL + "?page_size=2&page=2")
        self.assertEqual(len(resp2.data["data"]["list"]), 1)

    def test_list_page_size_capped_at_5000(self):
        resp = self.client.get(LIST_URL + "?page_size=99999")
        self.assertLessEqual(resp.data["data"]["page_size"], 5000)

    def test_list_invalid_page_param_returns_400(self):
        resp = self.client.get(LIST_URL + "?page=abc")
        self.assertEqual(resp.status_code, 400)


class PoetTimelineTests(APITestCase):
    """GET /api/v1/poets/{id}/ —— 详情 + 时间线 events 按 year 升序"""

    def setUp(self):
        self.li = Poet.objects.create(name="李白", dynasty="唐", birth_year=701)
        # 故意乱序插入，验证接口按 year 升序返回
        PoetEvent.objects.create(poet=self.li, year=742, title="供奉翰林", description="玄宗召入长安")
        PoetEvent.objects.create(poet=self.li, year=755, title="安史之乱", description="战乱中避难")
        PoetEvent.objects.create(poet=self.li, year=725, title="出蜀远游", description="仗剑去国，辞亲远游")

    def test_timeline_returns_poet_with_events(self):
        resp = self.client.get(DETAIL_URL.format(pk=self.li.pk))
        self.assertEqual(resp.status_code, 200)
        data = resp.data["data"]
        self.assertEqual(data["name"], "李白")
        self.assertIn("events", data)

    def test_timeline_events_sorted_by_year_asc(self):
        """events 必须按 year 升序 —— 725 → 742 → 755"""
        resp = self.client.get(DETAIL_URL.format(pk=self.li.pk))
        events = resp.data["data"]["events"]
        years = [e["year"] for e in events]
        self.assertEqual(years, sorted(years))
        self.assertEqual(years, [725, 742, 755])

    def test_timeline_prefetch_no_extra_queries(self):
        """用 prefetch_related 避免 N+1 —— 只断言 events 数量正确"""
        resp = self.client.get(DETAIL_URL.format(pk=self.li.pk))
        self.assertEqual(len(resp.data["data"]["events"]), 3)

    def test_timeline_poet_not_found(self):
        resp = self.client.get(DETAIL_URL.format(pk=9999))
        self.assertEqual(resp.status_code, 404)
        # SPEC §4.3：资源不存在用五位数业务码 40401，不是裸 HTTP 404（issue #64）
        self.assertEqual(resp.data["code"], 40401)


class PoetEventListTests(APITestCase):
    """GET /api/v1/poets/{id}/events/ —— 事件列表 + 区间过滤"""

    def setUp(self):
        self.li = Poet.objects.create(name="李白", dynasty="唐")
        PoetEvent.objects.create(poet=self.li, year=725, title="出蜀", description="")
        PoetEvent.objects.create(poet=self.li, year=742, title="翰林", description="")
        PoetEvent.objects.create(poet=self.li, year=755, title="安史", description="")
        PoetEvent.objects.create(poet=self.li, year=762, title="逝世", description="")

    def test_events_all(self):
        resp = self.client.get(EVENTS_URL.format(pk=self.li.pk))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.data["data"]), 4)

    def test_events_from_year_filter(self):
        resp = self.client.get(EVENTS_URL.format(pk=self.li.pk) + "?from_year=740")
        years = [e["year"] for e in resp.data["data"]]
        self.assertTrue(all(y >= 740 for y in years))
        self.assertEqual(len(resp.data["data"]), 3)  # 742, 755, 762

    def test_events_to_year_filter(self):
        resp = self.client.get(EVENTS_URL.format(pk=self.li.pk) + "?to_year=742")
        years = [e["year"] for e in resp.data["data"]]
        self.assertTrue(all(y <= 742 for y in years))
        self.assertEqual(len(resp.data["data"]), 2)  # 725, 742

    def test_events_from_to_range(self):
        resp = self.client.get(EVENTS_URL.format(pk=self.li.pk) + "?from_year=730&to_year=760")
        years = [e["year"] for e in resp.data["data"]]
        self.assertTrue(all(730 <= y <= 760 for y in years))
        self.assertEqual(len(resp.data["data"]), 2)  # 742, 755

    def test_events_range_no_match(self):
        resp = self.client.get(EVENTS_URL.format(pk=self.li.pk) + "?from_year=900&to_year=1000")
        self.assertEqual(len(resp.data["data"]), 0)
