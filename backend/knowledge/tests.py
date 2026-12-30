"""v1.6 RAG 资料库接口测试

接缝：
1. **HTTP API 边界** —— 上传/列表/预览/入库/删除的权限、状态码、响应结构；
2. **服务层纯逻辑** —— 切块参数、来源字段、入库失败时状态回写。

向量库与 embedding 一律 mock：测试不依赖 Chroma 服务与外网 Key。
"""
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from rest_framework.test import APITestCase

from poems.models import Poem
from users.models import UserProfile

from . import services
from .models import KbDocument

User = get_user_model()

LIST_URL = '/api/v1/knowledge/documents'
LOGIN_URL = '/api/v1/auth/login'

# txt / md 固定排版的示范内容：两首唐诗，第二首换用「作者：」写法
POEM_TXT = (
    '《静夜思》\n'
    '李白 · 唐\n'
    '床前明月光\n'
    '疑是地上霜\n'
    '\n'
    '《咏鹅》\n'
    '作者：骆宾王\n'
    '朝代：唐\n'
    '鹅鹅鹅\n'
    '曲项向天歌\n'
)


def make_user(username, password='123456', role=UserProfile.ROLE_USER):
    user = User.objects.create_user(username=username, password=password)
    if role != UserProfile.ROLE_USER:
        user.profile.role = role
        user.profile.save(update_fields=['role'])
    return user


class KbApiTestCase(APITestCase):
    """公共准备：临时资料目录 + 管理员/普通用户 + 登录头。"""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp(prefix='kb-test-')
        self.addCleanup(lambda: __import__('shutil').rmtree(self.tmpdir, ignore_errors=True))
        self.override = override_settings(KB_DIR=self.tmpdir)
        self.override.enable()
        self.addCleanup(self.override.disable)

        self.admin = make_user('kb_admin', role=UserProfile.ROLE_ADMIN)
        self.member = make_user('kb_member')

    def headers(self, username, password='123456'):
        resp = self.client.post(LOGIN_URL, {'username': username, 'password': password}, format='json')
        return {'HTTP_AUTHORIZATION': f"Bearer {resp.data['data']['token']}"}

    def admin_headers(self):
        return self.headers('kb_admin')

    def member_headers(self):
        return self.headers('kb_member')

    def upload(self, name='讲义.txt', content='床前明月光，疑是地上霜。'.encode('utf-8'), headers=None, kind=None):
        upload = SimpleUploadedFile(name, content, content_type='text/plain')
        payload = {'file': upload}
        if kind:
            payload['kind'] = kind
        return self.client.post(
            LIST_URL, payload, format='multipart', **(headers or self.admin_headers())
        )

    def upload_poems(self, name='诗词.txt', content=None, headers=None):
        return self.upload(name=name, content=content or POEM_TXT.encode('utf-8'),
                           headers=headers, kind=KbDocument.KIND_POEM)


class UploadTest(KbApiTestCase):
    def test_member_cannot_upload(self):
        resp = self.upload(headers=self.member_headers())
        self.assertEqual(resp.status_code, 403)
        self.assertEqual(KbDocument.objects.count(), 0)

    def test_admin_upload_saves_file_and_record_without_ingest(self):
        resp = self.upload()
        self.assertEqual(resp.status_code, 200)
        data = resp.data['data']
        self.assertFalse(data['ingested'])
        self.assertEqual(data['ext'], 'txt')
        self.assertEqual(KbDocument.objects.count(), 1)
        document = KbDocument.objects.get()
        self.assertTrue((Path(self.tmpdir) / document.disk_name).exists())
        self.assertEqual(document.title, '讲义')

    def test_unsupported_extension_is_rejected(self):
        resp = self.upload(name='恶意.exe', content=b'MZ')
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.data['code'], 40001)
        self.assertEqual(KbDocument.objects.count(), 0)

    def test_missing_file_field_is_rejected(self):
        resp = self.client.post(LIST_URL, {}, format='multipart', **self.admin_headers())
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.data['code'], 40001)


class ListPreviewTest(KbApiTestCase):
    def test_member_cannot_list(self):
        resp = self.client.get(LIST_URL, **self.member_headers())
        self.assertEqual(resp.status_code, 403)

    def test_list_returns_items_and_health(self):
        with patch.object(services, 'health', return_value={'embedding_configured': True, 'chroma_ready': True}):
            resp = self.client.get(LIST_URL, **self.admin_headers())
        self.assertEqual(resp.status_code, 200)
        data = resp.data['data']
        self.assertEqual(data['count'], 0)
        self.assertTrue(data['health']['chroma_ready'])

    def test_preview_returns_extracted_text(self):
        self.upload(content='静夜思\n床前明月光\n疑是地上霜'.encode('utf-8'))
        document = KbDocument.objects.get()
        resp = self.client.get(f'{LIST_URL}/{document.pk}/preview', **self.admin_headers())
        self.assertEqual(resp.status_code, 200)
        body = resp.data['data']
        self.assertIn('床前明月光', body['content'])
        self.assertFalse(body['truncated'])

    def test_preview_missing_document_returns_40401(self):
        resp = self.client.get(f'{LIST_URL}/9999/preview', **self.admin_headers())
        self.assertEqual(resp.status_code, 404)
        self.assertEqual(resp.data['code'], 40401)


class IngestTest(KbApiTestCase):
    def test_ingest_writes_chunks_and_marks_ingested(self):
        self.upload(content=('春眠不觉晓，处处闻啼鸟。' * 120).encode('utf-8'))
        document = KbDocument.objects.get()

        store = MagicMock()
        with patch.object(services, 'get_vector_store', return_value=store):
            resp = self.client.post(f'{LIST_URL}/{document.pk}/ingest', **self.admin_headers())

        self.assertEqual(resp.status_code, 200)
        data = resp.data['data']
        self.assertTrue(data['ingested'])
        self.assertGreater(data['chunk_count'], 1)
        document.refresh_from_db()
        self.assertEqual(data['chunk_count'], document.chunk_count)

        store.add_texts.assert_called_once()
        kwargs = store.add_texts.call_args.kwargs
        self.assertEqual(len(kwargs['texts']), kwargs['metadatas'].__len__())
        # 每块不超过 500 字（KB_CHUNK_SIZE）
        self.assertTrue(all(len(text) <= 500 for text in kwargs['texts']))
        # 来源文件名必须写进元数据，回答里才能标来源
        self.assertEqual(kwargs['metadatas'][0]['source'], '讲义.txt')
        self.assertEqual(kwargs['metadatas'][0]['doc_id'], document.pk)

    def test_ingest_clears_old_chunks_before_rewrite(self):
        self.upload()
        document = KbDocument.objects.get()
        store = MagicMock()
        with patch.object(services, 'get_vector_store', return_value=store):
            self.client.post(f'{LIST_URL}/{document.pk}/ingest', **self.admin_headers())
        store.delete.assert_called_once_with(where={'doc_id': document.pk})

    def test_ingest_when_vector_store_down_returns_50301_and_marks_failed(self):
        self.upload()
        document = KbDocument.objects.get()
        with patch.object(services, 'get_vector_store', side_effect=services.RagUnavailable('向量库未启动')):
            resp = self.client.post(f'{LIST_URL}/{document.pk}/ingest', **self.admin_headers())

        self.assertEqual(resp.status_code, 503)
        self.assertEqual(resp.data['code'], 50301)
        document.refresh_from_db()
        self.assertFalse(document.ingested)
        self.assertIn('向量库未启动', document.error)

    def test_member_cannot_ingest(self):
        self.upload()
        document = KbDocument.objects.get()
        resp = self.client.post(f'{LIST_URL}/{document.pk}/ingest', **self.member_headers())
        self.assertEqual(resp.status_code, 403)


class DeleteTest(KbApiTestCase):
    def test_delete_removes_record_vectors_and_file(self):
        self.upload()
        document = KbDocument.objects.get()
        path = Path(self.tmpdir) / document.disk_name
        self.assertTrue(path.exists())

        store = MagicMock()
        with patch.object(services, 'get_vector_store', return_value=store):
            resp = self.client.delete(f'{LIST_URL}/{document.pk}', **self.admin_headers())

        self.assertEqual(resp.status_code, 200)
        self.assertEqual(KbDocument.objects.count(), 0)
        self.assertFalse(path.exists())
        store.delete.assert_called_once_with(where={'doc_id': document.pk})

    def test_delete_survives_vector_store_down(self):
        self.upload()
        document = KbDocument.objects.get()
        with patch.object(services, 'get_vector_store', side_effect=services.RagUnavailable('挂了')):
            resp = self.client.delete(f'{LIST_URL}/{document.pk}', **self.admin_headers())
        # 向量库不可用不应阻断删除记录，否则脏数据删不掉
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(KbDocument.objects.count(), 0)

    def test_member_cannot_delete(self):
        self.upload()
        document = KbDocument.objects.get()
        resp = self.client.delete(f'{LIST_URL}/{document.pk}', **self.member_headers())
        self.assertEqual(resp.status_code, 403)


class SplitAndSearchTest(APITestCase):
    """服务层：切块与检索结果的字段约定。"""

    def test_split_respects_chunk_size(self):
        text = '诗' * 1200
        chunks = services.split_text(text)
        self.assertGreaterEqual(len(chunks), 3)
        self.assertTrue(all(len(chunk) <= 500 for chunk in chunks))

    def test_split_drops_blank_chunks(self):
        self.assertEqual(services.split_text('   \n\n  '), [])

    def test_search_returns_source_and_content(self):
        store = MagicMock()
        doc = MagicMock()
        doc.metadata = {'source': '唐诗讲义.md', 'title': '唐诗讲义', 'chunk_index': 2}
        doc.page_content = '李白 701 年出生'
        store.similarity_search_with_relevance_scores.return_value = [(doc, 0.83)]

        with patch.object(services, 'get_vector_store', return_value=store):
            result = services.search_docs('李白 生平', 3)

        self.assertEqual(result['count'], 1)
        item = result['items'][0]
        self.assertEqual(item['source'], '唐诗讲义.md')
        self.assertEqual(item['score'], 0.83)
        self.assertIn('李白', item['content'])

    def test_search_empty_query_rejected(self):
        with self.assertRaises(services.DocumentError):
            services.search_docs('   ')

    def test_extract_text_rejects_unknown_extension(self):
        import tempfile as temp

        path = Path(temp.mkdtemp()) / 'a.exe'
        path.write_bytes(b'MZ')
        with self.assertRaises(services.DocumentError):
            services.extract_text(path)


class PoemDataTest(KbApiTestCase):
    """诗词数据文件：解析预览 → 导入诗词库（导完能在诗词库管理页看到）。"""

    def test_poem_kind_accepts_csv(self):
        csv_text = 'title,content,poet_name,dynasty\n静夜思,床前明月光,李白,唐\n'
        resp = self.upload(name='诗词.csv', content=csv_text.encode('utf-8'), kind=KbDocument.KIND_POEM)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['data']['kind'], KbDocument.KIND_POEM)

    def test_doc_kind_rejects_csv(self):
        resp = self.upload(name='诗词.csv', content=b'title,content\n', kind=KbDocument.KIND_DOC)
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.data['code'], 40001)

    def test_poem_kind_rejects_pdf(self):
        resp = self.upload(name='讲义.pdf', content=b'%PDF-1.4', kind=KbDocument.KIND_POEM)
        self.assertEqual(resp.status_code, 400)

    def test_preview_parses_fixed_text_layout(self):
        self.upload_poems()
        document = KbDocument.objects.get()
        resp = self.client.get(f'{LIST_URL}/{document.pk}/poem-preview', **self.admin_headers())
        self.assertEqual(resp.status_code, 200)
        data = resp.data['data']
        self.assertEqual(data['total'], 2)
        self.assertEqual(data['valid_count'], 2)
        first = data['items'][0]
        self.assertEqual(first['title'], '静夜思')
        self.assertEqual(first['poet_name'], '李白')
        self.assertEqual(first['dynasty'], '唐')
        self.assertEqual(data['items'][1]['poet_name'], '骆宾王')
        # 预览不写库
        self.assertEqual(Poem.objects.count(), 0)

    def test_preview_flags_duplicate_and_invalid(self):
        Poem.objects.create(title='静夜思', content='床前明月光\n疑是地上霜')
        csv_text = (
            'title,content,poet_name\n'
            '静夜思,"床前明月光\n疑是地上霜",李白\n'
            '缺正文,,王维\n'
        )
        self.upload(name='诗词.csv', content=csv_text.encode('utf-8'), kind=KbDocument.KIND_POEM)
        document = KbDocument.objects.get()
        data = self.client.get(
            f'{LIST_URL}/{document.pk}/poem-preview', **self.admin_headers()
        ).data['data']
        self.assertEqual(data['duplicate_count'], 1)
        self.assertEqual(data['invalid_count'], 1)
        self.assertFalse(data['items'][1]['valid'])
        self.assertTrue(data['items'][1]['reason'])

    def test_import_creates_poems_and_skips_duplicates(self):
        self.upload_poems()
        document = KbDocument.objects.get()

        first = self.client.post(
            f'{LIST_URL}/{document.pk}/poem-import', **self.admin_headers()
        )
        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.data['data']['created'], 2)
        self.assertEqual(Poem.objects.count(), 2)
        document.refresh_from_db()
        # 状态落库：管理页「状态」列据此从「待导入」变「已导入 · N 首」
        self.assertTrue(document.poem_imported)
        self.assertEqual(document.poem_imported_count, 2)
        self.assertEqual(Poem.objects.get(title='静夜思').poet.name, '李白')
        self.assertEqual(Poem.objects.get(title='静夜思').dynasty, '唐')

        # 再导一次：同题同文视为重复，不新增，也不重复计数
        second = self.client.post(
            f'{LIST_URL}/{document.pk}/poem-import', **self.admin_headers()
        )
        self.assertEqual(second.data['data']['created'], 0)
        self.assertEqual(second.data['data']['skipped'], 2)
        self.assertEqual(Poem.objects.count(), 2)
        document.refresh_from_db()
        self.assertEqual(document.poem_imported_count, 2)

    def test_import_rejects_doc_kind(self):
        self.upload()  # 默认 DOC
        document = KbDocument.objects.get()
        resp = self.client.post(f'{LIST_URL}/{document.pk}/poem-import', **self.admin_headers())
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.data['code'], 40001)

    def test_member_cannot_preview_or_import_poems(self):
        self.upload_poems()
        document = KbDocument.objects.get()
        preview = self.client.get(
            f'{LIST_URL}/{document.pk}/poem-preview', **self.member_headers()
        )
        self.assertEqual(preview.status_code, 403)
        imported = self.client.post(
            f'{LIST_URL}/{document.pk}/poem-import', **self.member_headers()
        )
        self.assertEqual(imported.status_code, 403)
        self.assertEqual(Poem.objects.count(), 0)
