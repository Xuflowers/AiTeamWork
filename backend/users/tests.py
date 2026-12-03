"""M1/M5 用户资料测试。

接缝（已与用户确认）：
1. 模型层——创建账号后读取其资料，只断言外部可观察的数据。
2. 后台——以管理员身份访问后台页面，断言页面上看得到的内容。
3. 迁移——通过真实迁移执行器前进/回退，断言升级后旧账号拥有资料、回滚后不残留资料表。
"""
import re
from importlib import import_module

from django.apps import apps as global_apps
from django.contrib.auth import get_user_model
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TestCase, TransactionTestCase

from .models import UserProfile

User = get_user_model()

MIGRATION = import_module("users.migrations.0002_userprofile")

CELL = r'<t[dh] class="field-{field}[^"]*">(.*?)</t[dh]>'
HEADER = r'<th scope="col" class="[^"]*column-(\w+)[^"]*"'


def make_user(username, password="123456", **extra):
    return User.objects.create_user(username=username, password=password, **extra)


def cells(html, field):
    """取出后台列表某一列的单元格文本（去掉标签）。"""
    return [re.sub(r"<[^>]+>", "", m).strip() for m in re.findall(CELL.format(field=field), html)]


class UserProfileDefaultsTests(TestCase):
    def test_new_regular_user_gets_profile_with_user_role(self):
        user = make_user("alice")

        profile = user.profile
        self.assertEqual(profile.role, "USER")
        self.assertEqual(profile.status, "ACTIVE")

    def test_new_superuser_gets_admin_role(self):
        user = User.objects.create_superuser(
            username="boss", email="boss@example.com", password="123456"
        )

        self.assertEqual(user.profile.role, "ADMIN")


class UserProfileAdminTests(TestCase):
    """管理员能在后台看到并维护用户资料。"""

    def setUp(self):
        self.admin = User.objects.create_superuser(
            username="site_admin", email="site_admin@example.com", password="123456"
        )
        self.client.force_login(self.admin)

    def changelist(self, params=None):
        resp = self.client.get("/admin/users/userprofile/", params or {})
        self.assertEqual(resp.status_code, 200)
        return resp.content.decode()

    def test_changelist_shows_role_status_and_created_at_columns(self):
        make_user("alice")

        html = self.changelist()

        headers = re.findall(HEADER, html)
        self.assertIn("role", headers)
        self.assertIn("status", headers)
        self.assertIn("created_at", headers)

    def test_changelist_row_shows_each_user_role_and_status(self):
        make_user("alice")
        boss = make_user("deputy")
        UserProfile.objects.filter(user_id=boss.pk).update(role="ADMIN", status="DISABLED")

        html = self.changelist()

        rows = dict(zip(cells(html, "user"), zip(cells(html, "role"), cells(html, "status"))))
        self.assertEqual(rows["alice"], ("普通用户", "正常"))
        self.assertEqual(rows["deputy"], ("管理员", "已禁用"))

    def test_filter_by_role_hides_other_roles(self):
        make_user("alice")
        boss = make_user("deputy")
        UserProfile.objects.filter(user_id=boss.pk).update(role="ADMIN")

        html = self.changelist({"role": "USER"})

        usernames = cells(html, "user")
        self.assertIn("alice", usernames)
        self.assertNotIn("deputy", usernames)

    def test_filter_by_status_hides_active_users(self):
        make_user("alice")
        frozen = make_user("frozen")
        UserProfile.objects.filter(user_id=frozen.pk).update(status="DISABLED")

        html = self.changelist({"status": "DISABLED"})

        usernames = cells(html, "user")
        self.assertIn("frozen", usernames)
        self.assertNotIn("alice", usernames)

    def test_search_by_username_hides_non_matching_users(self):
        make_user("alice")
        make_user("bob")

        html = self.changelist({"q": "alice"})

        usernames = cells(html, "user")
        self.assertIn("alice", usernames)
        self.assertNotIn("bob", usernames)

    def test_admin_can_edit_role_and_status(self):
        target = make_user("alice")
        url = f"/admin/users/userprofile/{target.profile.pk}/change/"

        resp = self.client.post(
            url,
            {"user": target.pk, "role": "ADMIN", "status": "DISABLED", "_save": "保存"},
            follow=True,
        )

        self.assertEqual(resp.status_code, 200)
        target.profile.refresh_from_db()
        self.assertEqual(target.profile.role, "ADMIN")
        self.assertEqual(target.profile.status, "DISABLED")


class BackfillExistingUsersTests(TransactionTestCase):
    """升级前已存在的账号在迁移后获得资料；重复执行不产生重复。"""

    before = [("users", "0001_seed_admin")]
    after = [("users", "0002_userprofile")]

    def _migrate(self, targets):
        executor = MigrationExecutor(connection)
        executor.loader.build_graph()
        executor.migrate(targets)
        return executor.loader.project_state(targets).apps

    def tearDown(self):
        self._migrate(self.after)
        super().tearDown()

    def test_existing_regular_user_gains_profile_with_user_role(self):
        old_apps = self._migrate(self.before)
        old_apps.get_model("auth", "User").objects.create(
            username="legacy", password="x", is_superuser=False
        )

        new_apps = self._migrate(self.after)
        NewUser = new_apps.get_model("auth", "User")
        NewProfile = new_apps.get_model("users", "UserProfile")
        legacy = NewUser.objects.get(username="legacy")

        self.assertEqual(NewProfile.objects.get(user_id=legacy.pk).role, "USER")

    def test_existing_superuser_gains_admin_role(self):
        old_apps = self._migrate(self.before)
        old_apps.get_model("auth", "User").objects.create(
            username="oldboss", password="x", is_superuser=True
        )

        new_apps = self._migrate(self.after)
        NewUser = new_apps.get_model("auth", "User")
        NewProfile = new_apps.get_model("users", "UserProfile")
        boss = NewUser.objects.get(username="oldboss")

        self.assertEqual(NewProfile.objects.get(user_id=boss.pk).role, "ADMIN")

    def test_rollback_removes_profile_table(self):
        self._migrate(self.after)
        self.assertTrue(table_exists())

        self._migrate(self.before)

        self.assertFalse(table_exists())


class BackfillIdempotenceTests(TestCase):
    """回填只补缺失资料，不产生重复行，也不覆盖人工改过的值。"""

    def test_existing_role_and_status_are_kept(self):
        user = make_user("pinned")
        UserProfile.objects.filter(user_id=user.pk).update(role="ADMIN", status="DISABLED")

        MIGRATION.backfill_profiles(global_apps, None)

        user.profile.refresh_from_db()
        self.assertEqual(user.profile.role, "ADMIN")
        self.assertEqual(user.profile.status, "DISABLED")
        self.assertEqual(UserProfile.objects.filter(user_id=user.pk).count(), 1)

    def test_missing_profile_is_created(self):
        user = make_user("orphan")
        UserProfile.objects.filter(user_id=user.pk).delete()

        MIGRATION.backfill_profiles(global_apps, None)

        self.assertEqual(UserProfile.objects.get(user_id=user.pk).role, "USER")


def table_exists():
    with connection.cursor() as cursor:
        cursor.execute("show tables like 'user_profiles'")
        return bool(cursor.fetchall())
