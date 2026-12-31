"""v1.6 MCP + Agent 的单元测试

只测不需要真实模型的纯逻辑与协议边界：
- 工具输出的内容块压平（智谱不认 list 结构，这条错了模型就会瞎编）
- /chat/stream 的鉴权、参数校验、SSE 响应头
- MCP 工具服务的工具清单（不依赖模型，只验证注册与鉴权拦截）

真实 Agent 的联调见 backend/_check_agent.py，需要 AI_API_KEY 与 MCP 服务在跑，
不放自动化测试里，避免 CI / 无网环境必然失败。
"""
from __future__ import annotations

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from ai.agent import _flatten_tool_content
from users.authentication import generate_token

User = get_user_model()


class FlattenToolContentTests(TestCase):
    def test_text_blocks_join_to_plain_string(self):
        blocks = [
            {'type': 'text', 'text': '{"poem_count": 94}'},
            {'type': 'text', 'text': ''},
        ]
        self.assertEqual(_flatten_tool_content(blocks), '{"poem_count": 94}')

    def test_plain_string_passthrough(self):
        self.assertEqual(_flatten_tool_content('ok'), 'ok')

    def test_dict_falls_back_to_string(self):
        self.assertIn('poem_count', _flatten_tool_content({'poem_count': 94}))


class ChatStreamEndpointTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='stream_user', password='Passw0rd!23')
        self.client = APIClient()

    def test_requires_login(self):
        resp = self.client.post('/api/v1/chat/stream', {'message': '你好'}, format='json')
        self.assertEqual(resp.status_code, 401)
        self.assertEqual(resp.json()['code'], 40101)

    def test_rejects_empty_message(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {generate_token(self.user)}')
        resp = self.client.post('/api/v1/chat/stream', {'message': ''}, format='json')
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json()['code'], 40001)

    def test_rejects_bad_history(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {generate_token(self.user)}')
        resp = self.client.post(
            '/api/v1/chat/stream',
            {'message': '你好', 'history': [{'role': 'system', 'content': 'x'}]},
            format='json',
        )
        self.assertEqual(resp.status_code, 400)

    def test_stream_headers_and_first_event(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {generate_token(self.user)}')
        resp = self.client.post('/api/v1/chat/stream', {'message': '你好'}, format='json')
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp['Content-Type'].startswith('text/event-stream'))
        self.assertEqual(resp['X-Accel-Buffering'], 'no')
        # 只取第一条事件：后续会真的调模型，单测里不消耗额度
        first_line = next(iter(resp.streaming_content)).decode('utf-8').strip()
        self.assertTrue(first_line.startswith('data: '))
        self.assertIn('"type": "status"', first_line)


class ChatAskEndpointTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='ask_user', password='Passw0rd!23')
        self.client = APIClient()
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {generate_token(self.user)}')

    def test_requires_login(self):
        resp = APIClient().post('/api/v1/chat/ask', {'message': '你好'}, format='json')
        self.assertEqual(resp.status_code, 401)

    def test_rejects_missing_message(self):
        resp = self.client.post('/api/v1/chat/ask', {}, format='json')
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json()['code'], 40001)


class McpServerToolTests(TestCase):
    """MCP 工具服务是独立进程，这里只验证工具注册与鉴权函数，不拉起服务。"""

    def test_tools_registered(self):
        import mcp_server

        names = {tool.name for tool in mcp_server.mcp._tool_manager.list_tools()}
        self.assertEqual(
            names,
            {'search_poems', 'get_poem_detail', 'get_platform_stats', 'get_poet_timeline',
             'search_course_docs'},
        )

    def test_missing_token_rejected(self):
        import mcp_server

        user, error = mcp_server._resolve_user({})
        self.assertIsNone(user)
        self.assertIn('登录', error)

    def test_invalid_token_rejected(self):
        import mcp_server

        user, error = mcp_server._resolve_user({'authorization': 'Bearer not-a-token'})
        self.assertIsNone(user)
        self.assertIn('无效', error)
