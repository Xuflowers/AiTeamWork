"""poems 应用测试 —— M2 诗词库（接口 #4–7 + G12）

跑法（backend/ 下）::

    python manage.py test poems -v 2

用的是 settings.py 里配置的数据库（MySQL），测试期间 Django 会另建
test_poetry_platform 库并在结束时销毁，不碰演示用的 poetry_platform 数据。
"""
import io
import json

from django.contrib.auth.models import User
from django.test import TestCase
from rest_framework.test import APIClient

from poets.models import Poet

from django.core.management import call_command

from .models import Poem


class PoemApiTestBase(TestCase):
    def setUp(self):
        # 演示管理员由 users/migrations/0001_seed_admin.py 在测试库建库时已创建，
        # 这里复用而不是再 create 一个同名用户（否则 username 唯一约束冲突）。
        self.admin, created = User.objects.get_or_create(
            username='admin',
            defaults={'email': 'admin@example.com', 'is_staff': True, 'is_superuser': True})
        if created:
            self.admin.set_password('123456')
        self.admin.is_staff = True
        self.admin.is_superuser = True
        self.admin.save()
        self.member = User.objects.create_user(
            username='member', password='123456', is_staff=False)
        self.li_bai = Poet.objects.create(name='李白', dynasty=Poet.Dynasties.TANG, birth_year=701, death_year=762)
        self.du_fu = Poet.objects.create(name='杜甫', dynasty=Poet.Dynasties.TANG, birth_year=712, death_year=770)
        self.su_shi = Poet.objects.create(name='苏轼', dynasty=Poet.Dynasties.SONG, birth_year=1037, death_year=1101)

        self.poem1 = Poem.objects.create(
            poet=self.li_bai, title='静夜思', content='床前明月光，疑是地上霜。',
            dynasty=Poet.Dynasties.TANG, tags=['思乡', '五言绝句'])
        self.poem2 = Poem.objects.create(
            poet=self.du_fu, title='春望', content='国破山河在，城春草木深。',
            dynasty=Poet.Dynasties.TANG, tags=['家国', '五言律诗'])
        self.poem3 = Poem.objects.create(
            poet=self.su_shi, title='水调歌头', content='明月几时有，把酒问青天。',
            dynasty=Poet.Dynasties.SONG, tags=['咏月', '宋词'])

        self.client = APIClient()

    def as_admin(self):
        self.client.force_authenticate(user=self.admin)

    def as_member(self):
        self.client.force_authenticate(user=self.member)

    def body(self, response):
        return response.json()


class PoemListTest(PoemApiTestBase):
    """接口 #4 GET /api/v1/poems"""

    def test_list_returns_envelope_and_pagination(self):
        response = self.client.get('/api/v1/poems')
        self.assertEqual(response.status_code, 200)
        data = self.body(response)
        self.assertEqual(data['code'], 0)
        self.assertIn('list', data['data'])
        self.assertEqual(data['data']['total'], 3)
        self.assertEqual(len(data['data']['list']), 3)
        # 列表不带正文，省流量
        self.assertNotIn('content', data['data']['list'][0])

    def test_filter_by_dynasty(self):
        data = self.body(self.client.get('/api/v1/poems', {'dynasty': '唐'}))
        self.assertEqual(data['data']['total'], 2)

    def test_filter_by_poet_name_and_id(self):
        data = self.body(self.client.get('/api/v1/poems', {'poet': '李白'}))
        self.assertEqual(data['data']['total'], 1)
        self.assertEqual(data['data']['list'][0]['title'], '静夜思')

        data = self.body(self.client.get('/api/v1/poems', {'poet': self.du_fu.id}))
        self.assertEqual(data['data']['total'], 1)
        self.assertEqual(data['data']['list'][0]['title'], '春望')

    def test_filter_by_tag(self):
        data = self.body(self.client.get('/api/v1/poems', {'tag': '思乡'}))
        self.assertEqual(data['data']['total'], 1)

    def test_filter_by_keyword_hits_title_and_content(self):
        self.assertEqual(self.body(self.client.get('/api/v1/poems', {'keyword': '春望'}))['data']['total'], 1)
        self.assertEqual(self.body(self.client.get('/api/v1/poems', {'keyword': '明月'}))['data']['total'], 2)

    def test_page_size(self):
        data = self.body(self.client.get('/api/v1/poems', {'page': 2, 'size': 2}))
        self.assertEqual(data['data']['total'], 3)
        self.assertEqual(len(data['data']['list']), 1)

    def test_trailing_slash_also_works(self):
        self.assertEqual(self.client.get('/api/v1/poems/').status_code, 200)

    def test_page_out_of_range_returns_empty_list(self):
        """删光最后一页后前端还停在旧页码，接口要给空列表而不是 404。"""
        response = self.client.get('/api/v1/poems', {'page': 99})
        self.assertEqual(response.status_code, 200, response.content)
        data = self.body(response)['data']
        self.assertEqual(data['list'], [])
        self.assertEqual(data['total'], 3)

    def test_page_not_a_number_returns_empty_list(self):
        response = self.client.get('/api/v1/poems', {'page': 'abc'})
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(self.body(response)['data']['list'], [])

    def test_filter_by_dynasty_alias(self):
        """分享链接里写成「唐代」也要筛到「唐」的数据。"""
        data = self.body(self.client.get('/api/v1/poems', {'dynasty': '唐代'}))
        self.assertEqual(data['data']['total'], 2)


class PoemCreateTest(PoemApiTestBase):
    """接口 #5 POST /api/v1/poems —— G3 手工录入"""

    def test_admin_can_create(self):
        self.as_admin()
        payload = {
            'title': '登鹳雀楼',
            'content': '白日依山尽，黄河入海流。',
            'poet': self.li_bai.id,
            'translation': '太阳依傍山峦渐渐下落',
            'appreciation': '写景开阔',
            'tags': ['登高'],
        }
        response = self.client.post('/api/v1/poems', payload, format='json')
        self.assertEqual(response.status_code, 200, response.content)
        data = self.body(response)
        self.assertEqual(data['code'], 0)
        self.assertEqual(data['data']['title'], '登鹳雀楼')
        # dynasty 留空时从诗人档案继承
        self.assertEqual(data['data']['dynasty'], '唐')
        self.assertTrue(Poem.objects.filter(title='登鹳雀楼').exists())

    def test_member_cannot_create(self):
        self.as_member()
        response = self.client.post('/api/v1/poems', {'title': 'x', 'content': 'y'}, format='json')
        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.body(response)['code'], 40301)

    def test_missing_title_returns_40001(self):
        self.as_admin()
        response = self.client.post('/api/v1/poems', {'content': '只有正文'}, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.body(response)['code'], 40001)


class PoemUpdateDeleteTest(PoemApiTestBase):
    """接口 #6 PUT /api/v1/poems/{id}、#7 DELETE /api/v1/poems/{id}"""

    def test_admin_can_update(self):
        self.as_admin()
        response = self.client.put(
            f'/api/v1/poems/{self.poem1.id}',
            {'title': '静夜思（修订）', 'content': self.poem1.content, 'poet': self.li_bai.id},
            format='json')
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(self.body(response)['data']['title'], '静夜思（修订）')
        self.poem1.refresh_from_db()
        self.assertEqual(self.poem1.title, '静夜思（修订）')

    def test_update_missing_poem_returns_40401(self):
        self.as_admin()
        response = self.client.put('/api/v1/poems/99999', {'title': 'x', 'content': 'y'}, format='json')
        self.assertEqual(response.status_code, 404)
        self.assertEqual(self.body(response)['code'], 40401)

    def test_admin_can_delete_and_reports_review_count(self):
        self.as_admin()
        from django.utils import timezone
        from review.models import ReviewItem
        ReviewItem.objects.create(
            user_id=self.member.id, poem=self.poem1, next_review_at=timezone.now())

        response = self.client.delete(f'/api/v1/poems/{self.poem1.id}')
        self.assertEqual(response.status_code, 200, response.content)
        data = self.body(response)
        self.assertEqual(data['data']['deleted_review_items'], 1)
        self.assertFalse(Poem.objects.filter(pk=self.poem1.id).exists())
        # F4 兜底：复习记录随诗词一并清理，不留孤儿
        self.assertEqual(ReviewItem.objects.filter(poem_id=self.poem1.id).count(), 0)

    def test_member_cannot_delete(self):
        self.as_member()
        response = self.client.delete(f'/api/v1/poems/{self.poem1.id}')
        self.assertEqual(response.status_code, 403)
        self.assertTrue(Poem.objects.filter(pk=self.poem1.id).exists())

    def test_delete_missing_poem_returns_40401(self):
        self.as_admin()
        response = self.client.delete('/api/v1/poems/99999')
        self.assertEqual(response.status_code, 404)
        self.assertEqual(self.body(response)['code'], 40401)


class PoemImportTest(PoemApiTestBase):
    """G12 POST /api/v1/poems/import —— JSON / CSV 批量导入"""

    def test_import_json_items(self):
        self.as_admin()
        payload = {'items': [
            {'title': '将进酒', 'content': '君不见黄河之水天上来。', 'poet_name': '李白', 'tags': ['豪放']},
            {'title': '静夜思', 'content': '床前明月光，疑是地上霜。'},  # 与已有数据重复
        ]}
        response = self.client.post('/api/v1/poems/import', payload, format='json')
        self.assertEqual(response.status_code, 200, response.content)
        data = self.body(response)['data']
        self.assertEqual(data['created'], 1)
        self.assertEqual(data['skipped'], 1)
        self.assertEqual(data['failed'], 0)
        self.assertTrue(Poem.objects.filter(title='将进酒').exists())

    def test_import_reports_invalid_rows_without_aborting(self):
        self.as_admin()
        payload = {'items': [
            {'title': '', 'content': ''},
            {'title': '无题', 'content': '相见时难别亦难。', 'poet_name': '李商隐'},
        ]}
        response = self.client.post('/api/v1/poems/import', payload, format='json')
        data = self.body(response)['data']
        self.assertEqual(data['created'], 1)
        self.assertEqual(data['failed'], 1)
        self.assertEqual(data['errors'][0]['index'], 1)

    def test_import_csv_upload(self):
        self.as_admin()
        csv_text = (
            'title,content,dynasty,poet_name,tags\n'
            '念奴娇,大江东去浪淘尽,宋,苏轼,豪放|宋词\n'
            '虞美人,春花秋月何时了,五代,李煜,婉约\n'
        )
        upload = io.BytesIO(csv_text.encode('utf-8'))
        upload.name = 'poems.csv'
        response = self.client.post('/api/v1/poems/import', {'file': upload}, format='multipart')
        self.assertEqual(response.status_code, 200, response.content)
        data = self.body(response)['data']
        self.assertEqual(data['created'], 2, data)
        poem = Poem.objects.get(title='念奴娇')
        self.assertEqual(poem.tags, ['豪放', '宋词'])
        self.assertEqual(poem.poet.name, '苏轼')
        # 新诗人自动建档
        self.assertTrue(Poet.objects.filter(name='李煜').exists())

    def test_member_cannot_import(self):
        self.as_member()
        response = self.client.post('/api/v1/poems/import', {'items': [{'title': 'a', 'content': 'b'}]}, format='json')
        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.body(response)['code'], 40301)

    def test_import_rejects_invalid_dynasty(self):
        """导入这条缝也必须守住朝代枚举，否则筛选里会冒出「宋朝」这种脏值。"""
        self.as_admin()
        payload = {'items': [
            {'title': '无题一', 'content': '正文一', 'dynasty': '宋朝人'},
            {'title': '无题二', 'content': '正文二', 'dynasty': '宋'},
        ]}
        response = self.client.post('/api/v1/poems/import', payload, format='json')
        self.assertEqual(response.status_code, 200, response.content)
        data = self.body(response)['data']
        self.assertEqual(data['created'], 1)
        self.assertEqual(data['failed'], 1)
        self.assertIn('dynasty', data['errors'][0]['reason'])
        self.assertFalse(Poem.objects.filter(title='无题一').exists())

    def test_import_normalizes_dynasty_alias(self):
        self.as_admin()
        payload = {'items': [
            {'title': '江雪', 'content': '千山鸟飞绝，万径人踪灭。', 'dynasty': '唐代', 'poet_name': '柳宗元'},
        ]}
        response = self.client.post('/api/v1/poems/import', payload, format='json')
        data = self.body(response)['data']
        self.assertEqual(data['created'], 1, data)
        poem = Poem.objects.get(title='江雪')
        self.assertEqual(poem.dynasty, Poet.Dynasties.TANG)
        # 自动建档的诗人也得是标准朝代
        self.assertEqual(poem.poet.dynasty, Poet.Dynasties.TANG)

    def test_import_unknown_dynasty_falls_back_for_new_poet(self):
        self.as_admin()
        payload = {'items': [
            {'title': '无名诗', 'content': '无名正文。', 'dynasty': '', 'poet_name': '无名氏'},
        ]}
        response = self.client.post('/api/v1/poems/import', payload, format='json')
        self.assertEqual(self.body(response)['data']['created'], 1)
        self.assertEqual(Poet.objects.get(name='无名氏').dynasty, Poet.Dynasties.OTHER)

    def test_import_csv_blank_poet_id_does_not_fail_row(self):
        """CSV 里 poet_id 列空着是常态，不能被当成「非整数」整行拒掉。"""
        self.as_admin()
        csv_text = (
            'title,content,poet_id,poet_name,dynasty\n'
            '陋室铭,山不在高有仙则名,,刘禹锡,唐\n'
        )
        upload = io.BytesIO(csv_text.encode('utf-8'))
        upload.name = 'poems.csv'
        response = self.client.post('/api/v1/poems/import', {'file': upload}, format='multipart')
        data = self.body(response)['data']
        self.assertEqual(data['created'], 1, data)
        self.assertEqual(data['failed'], 0, data)
        self.assertEqual(Poem.objects.get(title='陋室铭').poet.name, '刘禹锡')

    def test_import_reports_same_title_without_skipping(self):
        """同题不同正文照常入库，但要在 same_title 里提示可能录重了。"""
        self.as_admin()
        payload = {'items': [
            {'title': '静夜思', 'content': '另一版本的正文。'},
        ]}
        response = self.client.post('/api/v1/poems/import', payload, format='json')
        data = self.body(response)['data']
        self.assertEqual(data['created'], 1)
        self.assertEqual(data['same_title'], ['静夜思'])
        self.assertEqual(Poem.objects.filter(title='静夜思').count(), 2)

    def test_empty_payload_returns_40001(self):
        self.as_admin()
        response = self.client.post('/api/v1/poems/import', {}, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.body(response)['code'], 40001)


class PoemRetrieveTest(PoemApiTestBase):
    """单条详情 GET /api/v1/poems/{id} —— 编辑回填与前台阅读共用"""

    def test_retrieve_returns_full_detail(self):
        self.as_member()
        response = self.client.get(f'/api/v1/poems/{self.poem1.id}')
        self.assertEqual(response.status_code, 200)
        data = self.body(response)['data']
        self.assertEqual(data['title'], '静夜思')
        self.assertIn('content', data)
        self.assertEqual(data['poet_name'], '李白')
        self.assertEqual(data['dynasty'], '唐')

    def test_retrieve_missing_returns_40401(self):
        response = self.client.get('/api/v1/poems/99999')
        self.assertEqual(response.status_code, 404)
        self.assertEqual(self.body(response)['code'], 40401)

class SeedDemoPoemsCommandTest(TestCase):
    """管理命令 seed_demo_poems —— 保证演示数据可复现、幂等

    背景：库里曾出现 poem01/poem02/poem03 这种占位标题、LiBai/DuFu 这种
    英文作者名，以及《春晓》挂在李白名下、《静夜思》正文只有半首。
    这些错误靠手工改库无法复现，只能靠一个可重复执行的种子命令兜住。
    """

    def run_seed(self, *args):
        out = io.StringIO()
        call_command('seed_demo_poems', *args, stdout=out)
        return out.getvalue()

    def test_seed_creates_four_poets_and_five_poems(self):
        self.run_seed()
        self.assertEqual(Poet.objects.count(), 4)
        self.assertEqual(Poem.objects.count(), 5)
        for name in ('李白', '杜甫', '孟浩然', '王之涣'):
            self.assertTrue(Poet.objects.filter(name=name).exists(), name)

    def test_seed_is_idempotent(self):
        self.run_seed()
        poet_ids = list(Poet.objects.values_list('pk', flat=True))
        poem_ids = list(Poem.objects.values_list('pk', flat=True))
        self.run_seed()  # 第二次不应新建、不应改 id
        self.assertEqual(sorted(Poet.objects.values_list('pk', flat=True)), sorted(poet_ids))
        self.assertEqual(sorted(Poem.objects.values_list('pk', flat=True)), sorted(poem_ids))
        self.assertEqual(Poet.objects.count(), 4)
        self.assertEqual(Poem.objects.count(), 5)

    def test_seed_uses_real_titles_and_chinese_poet_names(self):
        self.run_seed()
        titles = set(Poem.objects.values_list('title', flat=True))
        self.assertIn('静夜思', titles)
        self.assertIn('春晓', titles)
        self.assertIn('登鹳雀楼', titles)
        for placeholder in ('poem01', 'poem02', 'poem03'):
            self.assertNotIn(placeholder, titles)

    def test_seed_fixes_wrong_poet_and_truncated_content(self):
        """《春晓》原本被挂在李白名下、正文是《静夜思》的；种子要改对。"""
        libai = Poet.objects.create(name='李白', dynasty='唐')
        wrong = Poem.objects.create(
            title='春晓', poet=libai, dynasty='唐',
            content='床前明月光。疑是地上霜。',
        )
        self.run_seed()
        wrong.refresh_from_db()
        self.assertEqual(wrong.poet.name, '孟浩然')
        self.assertTrue(wrong.content.startswith('春眠不觉晓'))

    def test_seed_removes_placeholder_poems_and_poets(self):
        placeholder_poet = Poet.objects.create(name='LiBai', dynasty='唐')
        Poem.objects.create(title='poem01', poet=placeholder_poet, dynasty='唐', content='x')
        self.run_seed()
        self.assertFalse(Poem.objects.filter(title='poem01').exists())
        self.assertFalse(Poet.objects.filter(name='LiBai').exists())

    def test_dry_run_changes_nothing(self):
        self.run_seed('--dry-run')
        self.assertEqual(Poet.objects.count(), 0)
        self.assertEqual(Poem.objects.count(), 0)
