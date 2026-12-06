"""收藏接口测试。

接缝：HTTP API 边界 —— 用真实 JWT 令牌鉴权（与 M1 一致）。

覆盖（SPEC #17 #18）：
- POST   /api/v1/favorites/{poemId}   收藏（幂等）
- DELETE /api/v1/favorites/{poemId}   取消收藏
- GET    /api/v1/favorites/           我的收藏列表
"""
from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from poems.models import Poem
from poets.models import Poet

User = get_user_model()

LIST_URL = "/api/v1/favorites/"
DETAIL_URL = "/api/v1/favorites/{poem_id}/"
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
        dynasty="唐",
    )


class FavoriteUnauthTests(APITestCase):
    """未登录访问 → 401"""

    def test_add_requires_auth(self):
        resp = self.client.post(DETAIL_URL.format(poem_id=1))
        self.assertEqual(resp.status_code, 401)

    def test_remove_requires_auth(self):
        resp = self.client.delete(DETAIL_URL.format(poem_id=1))
        self.assertEqual(resp.status_code, 401)

    def test_list_requires_auth(self):
        resp = self.client.get(LIST_URL)
        self.assertEqual(resp.status_code, 401)


class FavoriteAddTests(APITestCase):
    """POST /api/v1/favorites/{poemId} —— 收藏"""

    def setUp(self):
        self.user = make_user("fav_user")
        self.h = auth_headers(self.client, "fav_user")
        self.poem = seed_poem(1)

    def test_add_favorite(self):
        resp = self.client.post(
            DETAIL_URL.format(poem_id=self.poem.id), **self.h
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["code"], 0)
        self.assertTrue(resp.data["data"]["favorited"])

    def test_add_favorite_idempotent(self):
        """重复收藏同一首 → 仍然返回 favorited=True，不报错"""
        self.client.post(DETAIL_URL.format(poem_id=self.poem.id), **self.h)
        resp = self.client.post(
            DETAIL_URL.format(poem_id=self.poem.id), **self.h
        )
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.data["data"]["favorited"])
        # 数据库只有一条
        from favorites.models import Favorite
        self.assertEqual(
            Favorite.objects.filter(user_id=self.user.pk, poem_id=self.poem.id).count(),
            1,
        )

    def test_add_favorite_nonexistent_poem(self):
        resp = self.client.post(
            DETAIL_URL.format(poem_id=9999), **self.h
        )
        self.assertEqual(resp.status_code, 404)


class FavoriteRemoveTests(APITestCase):
    """DELETE /api/v1/favorites/{poemId} —— 取消收藏"""

    def setUp(self):
        self.user = make_user("fav_user2")
        self.h = auth_headers(self.client, "fav_user2")
        self.poem = seed_poem(1)
        self.client.post(DETAIL_URL.format(poem_id=self.poem.id), **self.h)

    def test_remove_favorite(self):
        resp = self.client.delete(
            DETAIL_URL.format(poem_id=self.poem.id), **self.h
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["data"]["favorited"], False)
        from favorites.models import Favorite
        self.assertFalse(
            Favorite.objects.filter(user_id=self.user.pk, poem_id=self.poem.id).exists()
        )

    def test_remove_not_favorited(self):
        """没收藏过就取消 → 不报错"""
        poem2 = seed_poem(2)
        resp = self.client.delete(
            DETAIL_URL.format(poem_id=poem2.id), **self.h
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["data"]["favorited"], False)


class FavoriteListTests(APITestCase):
    """GET /api/v1/favorites/ —— 我的收藏列表"""

    def setUp(self):
        self.user = make_user("fav_user3")
        self.h = auth_headers(self.client, "fav_user3")

    def test_list_empty(self):
        resp = self.client.get(LIST_URL, **self.h)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["data"], [])

    def test_list_after_add(self):
        poem1 = seed_poem(1)
        poem2 = seed_poem(2)
        self.client.post(DETAIL_URL.format(poem_id=poem1.id), **self.h)
        self.client.post(DETAIL_URL.format(poem_id=poem2.id), **self.h)
        resp = self.client.get(LIST_URL, **self.h)
        self.assertEqual(len(resp.data["data"]), 2)
        # 验证返回结构
        item = resp.data["data"][0]
        self.assertIn("poem_id", item)
        self.assertIn("title", item)
        self.assertIn("author", item)
        self.assertIn("created_at", item)

    def test_list_excludes_other_user(self):
        """A 用户收藏的诗词不会出现在 B 用户列表里"""
        other = make_user("fav_other")
        poem = seed_poem(1)
        self.client.post(DETAIL_URL.format(poem_id=poem.id), **self.h)  # 收藏
        other_h = auth_headers(self.client, "fav_other")
        resp = self.client.get(LIST_URL, **other_h)
        self.assertEqual(resp.data["data"], [])
