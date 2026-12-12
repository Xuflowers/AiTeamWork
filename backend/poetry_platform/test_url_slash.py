"""URL 结尾斜杠兼容性回归测试（issue #63）。

**为什么单独一个文件**：这个坑横跨 review / poets / favorites 三个 app，
不属于任何一个模块的职责范围。放在各 app 的 tests.py 里会重复三份，
且日后新增 app 时容易再漏。集中在这里，一处覆盖全部。

**背景**：Django 的 `APPEND_SLASH`（默认 True）只在请求路径不以 `/` 结尾时
补一个斜杠并重定向。这个机制对 GET 友好（浏览器跟着 301 走），但：

- **POST / PUT / PATCH**：Django 无法在保持请求体的前提下重定向，
  直接抛 `RuntimeError: You called this URL via POST, but the URL doesn't
  end in a slash and you have APPEND_SLASH set.` → **HTTP 500**；
- **DELETE**：返回 301，多数 HTTP 客户端不会自动跟随，等同于失败。

SPEC §4.2 的接口表写的是**不带斜杠**的路径，而这三个 app 原本只注册了
带斜杠的写法。照文档调 POST 会 500，是个真缺陷。

**修复方式**：每条 pattern 同时注册带斜杠和不带斜杠两份（对齐 `poems/urls.py`
的既有做法），命名用 `-noslash` 后缀。

**本文件钉住的行为**：两种写法都必须能通，且 POST 不得抛 RuntimeError。
"""
from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from favorites.models import Favorite
from poems.models import Poem
from poets.models import Poet

User = get_user_model()


def make_user(username="slash_tester", password="123456"):
    return User.objects.create_user(username=username, password=password)


class _Base(APITestCase):
    """登录 + 造一首诗词，供各测试复用。"""

    def setUp(self):
        self.user = make_user()
        self.client.force_authenticate(user=self.user)
        self.poem = Poem.objects.create(
            title="静夜思", dynasty="唐", content="床前明月光\n疑是地上霜"
        )


class ReviewSlashCompatTests(_Base):
    """review/ —— 4 条 pattern 各两种写法"""

    def test_init_without_trailing_slash_works(self):
        """POST /api/v1/review/init（不带斜杠）必须 200，不能 500。

        修复前：RuntimeError → 500。这是 issue #63 的主症状。
        """
        resp = self.client.post(
            "/api/v1/review/init", {"poem_ids": [self.poem.id]}, format="json"
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["code"], 0)
        self.assertEqual(resp.data["data"]["created"], 1)

    def test_init_with_trailing_slash_works(self):
        """带斜杠的原有写法不能因修复而失效。"""
        resp = self.client.post(
            "/api/v1/review/init/", {"poem_ids": [self.poem.id]}, format="json"
        )
        self.assertEqual(resp.status_code, 200)

    def test_both_spellings_hit_same_view(self):
        """两种写法的幂等语义一致：先不带斜杠建，再带斜杠应 skipped。"""
        self.client.post("/api/v1/review/init", {"poem_ids": [self.poem.id]}, format="json")
        resp = self.client.post(
            "/api/v1/review/init/", {"poem_ids": [self.poem.id]}, format="json"
        )
        self.assertEqual(resp.data["data"]["created"], 0)
        self.assertEqual(resp.data["data"]["skipped"], 1)

    def test_record_without_trailing_slash_works(self):
        """POST /api/v1/review/record（不带斜杠）不能 500。"""
        self.client.post("/api/v1/review/init/", {"poem_ids": [self.poem.id]}, format="json")
        resp = self.client.post(
            "/api/v1/review/record",
            {"poem_id": self.poem.id, "is_correct": True},
            format="json",
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["code"], 0)

    def test_list_both_spellings_work(self):
        """GET 两种写法都 200（原来不带斜杠是 301，靠客户端跟随）。"""
        for url in ("/api/v1/review", "/api/v1/review/"):
            with self.subTest(url=url):
                resp = self.client.get(url)
                self.assertEqual(resp.status_code, 200)

    def test_stats_both_spellings_work(self):
        for url in ("/api/v1/review/stats", "/api/v1/review/stats/"):
            with self.subTest(url=url):
                resp = self.client.get(url)
                self.assertEqual(resp.status_code, 200)

    # --- #64：业务码必须是五位数 ---

    def test_init_bad_payload_returns_40001(self):
        """poem_ids 非法 → HTTP 400 + code 40001（不是裸 400）。"""
        resp = self.client.post("/api/v1/review/init/", {"poem_ids": []}, format="json")
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.data["code"], 40001)

    def test_record_without_init_returns_40401(self):
        """未 init 就 record → HTTP 404 + code 40401（不是裸 404）。"""
        resp = self.client.post(
            "/api/v1/review/record",
            {"poem_id": self.poem.id, "is_correct": True},
            format="json",
        )
        self.assertEqual(resp.status_code, 404)
        self.assertEqual(resp.data["code"], 40401)


class PoetsSlashCompatTests(APITestCase):
    """poets/ —— 3 条 pattern 各两种写法"""

    def setUp(self):
        self.poet = Poet.objects.create(name="李白", dynasty="唐")

    def test_list_both_spellings_work(self):
        for url in ("/api/v1/poets", "/api/v1/poets/"):
            with self.subTest(url=url):
                resp = self.client.get(url)
                self.assertEqual(resp.status_code, 200)
                self.assertEqual(resp.data["code"], 0)

    def test_detail_both_spellings_work(self):
        for url in (f"/api/v1/poets/{self.poet.pk}", f"/api/v1/poets/{self.poet.pk}/"):
            with self.subTest(url=url):
                resp = self.client.get(url)
                self.assertEqual(resp.status_code, 200)

    def test_events_both_spellings_work(self):
        for url in (
            f"/api/v1/poets/{self.poet.pk}/events",
            f"/api/v1/poets/{self.poet.pk}/events/",
        ):
            with self.subTest(url=url):
                resp = self.client.get(url)
                self.assertEqual(resp.status_code, 200)

    def test_detail_not_found_returns_40401(self):
        """诗人不存在 → HTTP 404 + code 40401。"""
        resp = self.client.get("/api/v1/poets/999999")
        self.assertEqual(resp.status_code, 404)
        self.assertEqual(resp.data["code"], 40401)

    def test_list_bad_page_returns_40001(self):
        """page 非数字 → HTTP 400 + code 40001。"""
        resp = self.client.get("/api/v1/poets?page=abc")
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.data["code"], 40001)


class FavoritesSlashCompatTests(_Base):
    """favorites/ —— 2 条 pattern，POST 与 DELETE 两种方法"""

    def test_add_without_trailing_slash_works(self):
        """POST /api/v1/favorites/{id}（不带斜杠）必须 200，不能 500。"""
        resp = self.client.post(f"/api/v1/favorites/{self.poem.id}")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["data"]["favorited"], True)
        self.assertTrue(
            Favorite.objects.filter(user=self.user, poem=self.poem).exists()
        )

    def test_remove_without_trailing_slash_works(self):
        """DELETE /api/v1/favorites/{id}（不带斜杠）必须 200，不能 301。"""
        Favorite.objects.create(user=self.user, poem=self.poem)
        resp = self.client.delete(f"/api/v1/favorites/{self.poem.id}")
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(
            Favorite.objects.filter(user=self.user, poem=self.poem).exists()
        )

    def test_add_and_remove_with_trailing_slash_still_work(self):
        """带斜杠的原有写法不能因修复而失效。"""
        resp = self.client.post(f"/api/v1/favorites/{self.poem.id}/")
        self.assertEqual(resp.status_code, 200)
        resp = self.client.delete(f"/api/v1/favorites/{self.poem.id}/")
        self.assertEqual(resp.status_code, 200)

    def test_list_both_spellings_work(self):
        for url in ("/api/v1/favorites", "/api/v1/favorites/"):
            with self.subTest(url=url):
                resp = self.client.get(url)
                self.assertEqual(resp.status_code, 200)

    def test_nonexistent_poem_returns_40401(self):
        """诗词不存在 → HTTP 404 + code 40401（不是裸 404）。"""
        resp = self.client.post("/api/v1/favorites/999999")
        self.assertEqual(resp.status_code, 404)
        self.assertEqual(resp.data["code"], 40401)
