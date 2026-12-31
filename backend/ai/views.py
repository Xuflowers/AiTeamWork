"""
ai app —— 三个 v1.5 AI 接口

SPEC §4.5：
  #24 POST /api/v1/ai/chat      多轮对话（+poem 上下文 + 历史）
  #26 POST /api/v1/ai/explain   错题讲解（ai_explanations 缓存）
  #27 GET  /api/v1/ai/status    可用性探测（永远 200）

三条红线在本模块的体现：
  ① 不拼 SQL —— 全部 ORM，Poem 存在性校验走 get()
  ② Key 缺失降级 —— client.call_llm() 永远 None，本模块判 None 返回 50301
  ③ 限流 + 超时 —— chat 接口按用户 20 次/分钟限流；超时由 client.py 管控
"""

from __future__ import annotations

import asyncio
import logging
import queue
import threading
import time
from collections import defaultdict
from typing import Optional

from django.db.models import Q
from django.http import StreamingHttpResponse
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from . import client
from .models import AiExplanation

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# 统一响应 & 错误码
# ---------------------------------------------------------------------------

# 业务码
CODE_OK = 0
CODE_BAD_REQUEST = 40001          # 请求体非法 / 参数缺失 / question_type 非法
CODE_NOT_FOUND = 40401             # poem_id 不存在
CODE_RATE_LIMIT = 40001            # 限流超限（SPEC：50301 是 AI 不可用，限流用 429 + 40001）
CODE_AI_UNAVAILABLE = 50301        # AI 不可用（Key 缺失 / 超时 / 上游错）

# HTTP 状态
HTTP_200 = status.HTTP_200_OK
HTTP_400 = status.HTTP_400_BAD_REQUEST
HTTP_404 = status.HTTP_404_NOT_FOUND
HTTP_429 = status.HTTP_429_TOO_MANY_REQUESTS
HTTP_503 = status.HTTP_503_SERVICE_UNAVAILABLE

QUESTION_TYPES = {
    'choice', 'judge', 'fill', 'match', 'arrange',
}


def _ok(data=None, message='ok', code=CODE_OK, http_status=HTTP_200) -> Response:
    """统一响应体：{code, message, data}"""
    resp = Response({'code': code, 'message': message, 'data': data})
    resp.status_code = http_status
    return resp


def _err(code: int, message: str, http_status: int) -> Response:
    """快捷错误响应"""
    return _ok(data=None, message=message, code=code, http_status=http_status)


# ---------------------------------------------------------------------------
# 限流：内存字典，每用户 20 次/分钟
# ---------------------------------------------------------------------------

# 结构 { user_id: [timestamp, timestamp, ...] }
# 用锁保护，避免并发下竞态
_rate_lock = threading.Lock()
_rate_buckets: dict[int, list[float]] = defaultdict(list)

RATE_LIMIT_PER_MIN = 20
RATE_WINDOW_SEC = 60


def _check_rate_limit(user_id: int) -> bool:
    """返回 True 表示允许，False 表示超限"""
    now = time.time()
    with _rate_lock:
        bucket = _rate_buckets[user_id]
        # 清理窗口外的
        bucket[:] = [t for t in bucket if now - t < RATE_WINDOW_SEC]
        if len(bucket) >= RATE_LIMIT_PER_MIN:
            return False
        bucket.append(now)
        return True


# ---------------------------------------------------------------------------
# 辅助：构建 poem 上下文（chat + explain 都要用）
# ---------------------------------------------------------------------------

def _get_poem_context(poem_id: int) -> Optional[str]:
    """取诗词正文 + 作者 + 朝代 + 译文 + 赏析，拼成给大模型看的上下文。

    poem_id 不存在返回 None（调用方判 None 返回 404）。
    """
    from poems.models import Poem

    poem = Poem.objects.filter(pk=poem_id).first()
    if not poem:
        return None

    poet_name = poem.poet.name if poem.poet else '未知'
    parts = [
        f'【诗词标题】{poem.title}',
        f'【朝代】{poem.dynasty or "未知"}',
        f'【作者】{poet_name}',
        f'【正文】{poem.content}',
    ]
    if poem.translation:
        parts.append(f'【译文】{poem.translation}')
    if poem.appreciation:
        parts.append(f'【赏析】{poem.appreciation}')
    return '\n'.join(parts)


# ---------------------------------------------------------------------------
# 辅助：平台元信息概览（总数 / 诗人 / 朝代 —— 让 AI 能回答 "你们有多少" 这类问题）
# ---------------------------------------------------------------------------

def _build_platform_overview() -> str:
    """总是注入给 chat 接口的平台概览。

    解决用户问 "你们平台有多少诗" / "有哪些诗人" / "覆盖哪些朝代" 这类问题时，
    关键词检索命不中 → AI 瞎回答的问题。
    每次 chat 都查一次（94 首诗 / 20 位诗人，两次 COUNT + 一次 DISTINCT，极轻量）。
    """
    from poems.models import Poem
    from poets.models import Poet

    poem_count = Poem.objects.count()
    poet_count = Poet.objects.count()
    dynasties = list(
        Poem.objects.exclude(dynasty='')
        .values_list('dynasty', flat=True)
        .distinct()
        .order_by('dynasty')
    )
    dynasty_str = '、'.join(dynasties) if dynasties else '（未标注）'

    # 最多列 15 位诗人，避免 prompt 太长
    top_poets = list(
        Poet.objects.values_list('name', flat=True)[:15]
    )
    poet_str = '、'.join(top_poets)

    return (
        f'【本平台诗词库概览 —— 请据此回答用户关于本平台数据的问题】\n'
        f'  · 诗词总数：{poem_count} 首\n'
        f'  · 诗人总数：{poet_count} 位\n'
        f'  · 覆盖朝代：{dynasty_str}\n'
        f'  · 主要诗人：{poet_str}'
    )


# ---------------------------------------------------------------------------
# 辅助：从用户 message 里自动检索本平台诗词库（chat 无 poem_id 时兜底）
# ---------------------------------------------------------------------------

AUTO_LOOKUP_MAX = 3   # 最多注入 3 首，避免 prompt 太长
AUTO_LOOKUP_MIN_LEN = 2  # 关键词最短 2 字，避免搜出太多噪音


def _auto_lookup_poems(message: str) -> str:
    """用户没传 poem_id 时，从 message 里搜本平台诗词库的诗名/作者/朝代。

    返回空字符串表示没命中任何平台诗词 —— 交给 AI 自由回答。

    检索策略（94 首诗 / 20 位诗人，极轻量）：
      1. 诗人名预加载（20 个），检查 message 里出现的诗人 → 筛诗
      2. 反向匹配：平台 title 是否被 message 包含（"静夜思" in "静夜思的作者是谁"）
      3. OR 模糊搜 title__icontains / content__icontains 全 message
    """
    from poems.models import Poem
    from poets.models import Poet

    matched_ids: set[int] = set()

    # 1. 诗人名匹配（20 个预加载，极快）
    poet_names = list(Poet.objects.values_list('name', flat=True))
    hit_poet_names = {n for n in poet_names if n and n in message}
    if hit_poet_names:
        matched_ids.update(
            Poem.objects.filter(poet__name__in=hit_poet_names).values_list('pk', flat=True)
        )

    # 2. 反向 title 匹配（94 首，检查 title 是否被 message 包含）
    for pk, title in Poem.objects.values_list('pk', 'title'):
        if title and title in message:
            matched_ids.add(pk)

    # 3. content 模糊匹配（兜底：搜正文片段）
    content_hits = Poem.objects.filter(content__icontains=message[:12]).values_list('pk', flat=True)
    matched_ids.update(content_hits)

    if not matched_ids:
        return ''

    poems = Poem.objects.filter(pk__in=matched_ids)[:AUTO_LOOKUP_MAX]
    hit_count = poems.count()

    # 拼成简短上下文
    lines = [f'【系统参考】本平台诗词库命中 {hit_count} 首相关诗词，请优先用这些内容回答：']
    for p in poems:
        poet_name = p.poet.name if p.poet else '未知'
        content_trim = (p.content or '')[:60].replace('\n', ' ')
        lines.append(f'  · 《{p.title}》{poet_name}（{p.dynasty or "?"}）: {content_trim}...')
    return '\n'.join(lines)


# ---------------------------------------------------------------------------
# #27 AI 可用性探测 GET /api/v1/ai/status
# ---------------------------------------------------------------------------

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def ai_status(request) -> Response:
    """永远返回 200；不可用时 available=false + reason 描述。"""
    from django.conf import settings

    api_key = getattr(settings, 'AI_API_KEY', '')

    if not api_key:
        return _ok(
            data={'available': False, 'model': getattr(settings, 'AI_MODEL', ''), 'reason': 'API key not configured'},
        )

    # 配置完整，不实际调上游（省 tokens），直接返回 available=true
    # 真正的上游异常会在 #24/#26 调用时返回 50301
    return _ok(
        data={'available': True, 'model': settings.AI_MODEL, 'reason': None},
    )


# ---------------------------------------------------------------------------
# #24 AI 对话 POST /api/v1/ai/chat
# ---------------------------------------------------------------------------

CHAT_SYSTEM_PROMPT = (
    '你是一个友好、博学的古诗词学习助手。'
    '回答应简洁、准确，适合中学生学习。'
    '涉及诗词原文时引用要准确；涉及历史背景时尽量说清楚朝代和关键人物。'
)

MAX_HISTORY_ROUNDS = 10
MAX_MESSAGE_LEN = 2000


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def ai_chat(request) -> Response:
    """POST /api/v1/ai/chat —— 多轮对话（可带诗词上下文 + 历史消息）。"""
    # 限流
    user_id = request.user.pk
    if not _check_rate_limit(user_id):
        return _err(CODE_RATE_LIMIT, f'限流：每用户每分钟 {RATE_LIMIT_PER_MIN} 次', HTTP_429)

    # 取请求体
    body = request.data or {}
    message = body.get('message')

    if not message or not isinstance(message, str):
        return _err(CODE_BAD_REQUEST, 'message 字段缺失或非字符串', HTTP_400)
    if not (1 <= len(message) <= MAX_MESSAGE_LEN):
        return _err(CODE_BAD_REQUEST, f'message 长度需 1–{MAX_MESSAGE_LEN} 字符', HTTP_400)

    poem_id = body.get('poem_id')
    history = body.get('history')

    # history 类型校验
    if history is not None:
        if not isinstance(history, list) or len(history) > MAX_HISTORY_ROUNDS * 2:
            return _err(CODE_BAD_REQUEST, f'history 需为数组，最多 {MAX_HISTORY_ROUNDS} 轮', HTTP_400)
        for item in history:
            if not isinstance(item, dict):
                return _err(CODE_BAD_REQUEST, 'history 元素需为对象', HTTP_400)
            role = item.get('role')
            content = item.get('content')
            if role not in ('user', 'assistant') or not isinstance(content, str):
                return _err(CODE_BAD_REQUEST, 'history 元素需含 role(user|assistant) + content 字符串', HTTP_400)

    # 上下文：system prompt + 平台概览（总是注入）+ poem 上下文（如果有）+ 自动检索命中（如果有）
    context_parts = [CHAT_SYSTEM_PROMPT]
    context_parts.append(_build_platform_overview())
    if poem_id is not None:
        try:
            poem_id_int = int(poem_id)
        except (TypeError, ValueError):
            return _err(CODE_BAD_REQUEST, 'poem_id 需为整数', HTTP_400)

        poem_ctx = _get_poem_context(poem_id_int)
        if poem_ctx is None:
            return _err(CODE_NOT_FOUND, f'poem_id={poem_id_int} 不存在', HTTP_404)
        context_parts.append(f'当前用户正在学习以下诗词，请以此为对话背景：\n{poem_ctx}')
    else:
        # 无指定 poem_id —— 自动从 message 里检索平台诗词库，命中则注入
        auto_ctx = _auto_lookup_poems(message)
        if auto_ctx:
            context_parts.append(auto_ctx)

    context = '\n\n'.join(context_parts)

    # 组装 messages
    messages = []
    messages.append({'role': 'system', 'content': context})
    if history:
        messages.extend(history)
    messages.append({'role': 'user', 'content': message})

    # 调大模型
    reply = client.call_llm(messages=messages)

    if reply is None:
        return _err(CODE_AI_UNAVAILABLE, 'AI 助手暂不可用', HTTP_503)

    return _ok(data={
        'reply': reply,
        'model': client.get_model_name(),
        'usage': {'prompt_tokens': 0, 'completion_tokens': 0},
    })


# ---------------------------------------------------------------------------
# #26 AI 错题讲解 POST /api/v1/ai/explain
# ---------------------------------------------------------------------------

EXPLAIN_SYSTEM_PROMPT = (
    '你是一位古诗词老师，正在给学生讲解一道错题。'
    '请结合题目类型和学生的作答，从诗词原文出发，解释为什么选这个/填这个答案。'
    '语言要亲切，像老师对学生说话。'
)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def ai_explain(request) -> Response:
    """POST /api/v1/ai/explain —— 错题讲解（带缓存）。"""
    body = request.data or {}
    poem_id = body.get('poem_id')
    question_type = body.get('question_type')
    your_answer = body.get('your_answer', '')

    # 参数校验
    if poem_id is None:
        return _err(CODE_BAD_REQUEST, 'poem_id 缺失', HTTP_400)
    try:
        poem_id_int = int(poem_id)
    except (TypeError, ValueError):
        return _err(CODE_BAD_REQUEST, 'poem_id 需为整数', HTTP_400)

    if not question_type or question_type not in QUESTION_TYPES:
        return _err(CODE_BAD_REQUEST, f'question_type 需为 {QUESTION_TYPES}', HTTP_400)

    # poem 存在性（红线：ORM 不拼 SQL）
    poem_ctx = _get_poem_context(poem_id_int)
    if poem_ctx is None:
        return _err(CODE_NOT_FOUND, f'poem_id={poem_id_int} 不存在', HTTP_404)

    # 查缓存
    cached = AiExplanation.objects.filter(
        poem_id=poem_id_int, question_type=question_type
    ).first()

    if cached:
        return _ok(data={
            'poem_id': poem_id_int,
            'question_type': question_type,
            'explanation': cached.explanation,
            'cached': True,
            'model': cached.model,
        })

    # 未命中 → 调 AI
    explain_prompt = (
        f'以下是这道题涉及的诗词：\n{poem_ctx}\n\n'
        f'题型：{question_type}\n'
        f'学生当时的作答：{your_answer or "（未记录）"}\n\n'
        '请给出一段详细但通俗的讲解，帮助学生理解为什么正确答案是这样。'
    )

    explanation = client.call_llm(prompt=explain_prompt, context=EXPLAIN_SYSTEM_PROMPT)

    if explanation is None:
        return _err(CODE_AI_UNAVAILABLE, 'AI 助手暂不可用', HTTP_503)

    # 落库（缓存未来同诗同题型的请求）
    from django.conf import settings as dj_settings
    AiExplanation.objects.create(
        poem_id=poem_id_int,
        question_type=question_type,
        explanation=explanation,
        model=dj_settings.AI_MODEL,
    )

    return _ok(data={
        'poem_id': poem_id_int,
        'question_type': question_type,
        'explanation': explanation,
        'cached': False,
        'model': dj_settings.AI_MODEL,
    })


# ---------------------------------------------------------------------------
# #25 自然语言搜诗 POST /api/v1/ai/search
# ---------------------------------------------------------------------------

SEARCH_MAX_QUERY_LEN = 200
DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 100


def _positive_int(value, default, upper=None):
    """把入参规整成正整数；非法值回落默认值，不报错。"""
    try:
        number = int(value)
    except (TypeError, ValueError):
        return default
    if number < 1:
        return default
    if upper is not None and number > upper:
        return upper
    return number


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def ai_search(request) -> Response:
    """POST /api/v1/ai/search —— 自然语言搜诗（SPEC §4.5 #25）。

    AI 只负责把自然语言翻成结构化条件；真正查询走 ORM 白名单过滤。
    AI 不可用时返回 50301，**不回退成关键字直搜**——否则用户会误以为 AI 生效。
    """
    from . import search
    from poems.serializers import PoemListSerializer

    body = request.data or {}
    query = body.get('query')

    if not query or not isinstance(query, str) or not query.strip():
        return _err(CODE_BAD_REQUEST, 'query 字段缺失或为空', HTTP_400)
    if len(query) > SEARCH_MAX_QUERY_LEN:
        return _err(
            CODE_BAD_REQUEST, f'query 长度不能超过 {SEARCH_MAX_QUERY_LEN} 字符', HTTP_400,
        )

    page = _positive_int(body.get('page'), default=1)
    size = _positive_int(body.get('size'), default=DEFAULT_PAGE_SIZE, upper=MAX_PAGE_SIZE)

    # AI 解析；返回 None 表示 AI 不可用
    parsed = search.parse_query(query.strip())
    if parsed is None:
        return _err(CODE_AI_UNAVAILABLE, 'AI 助手暂不可用', HTTP_503)

    queryset = search.build_queryset(parsed)
    total = queryset.count()

    offset = (page - 1) * size
    page_items = queryset[offset:offset + size]

    serializer = PoemListSerializer(page_items, many=True)
    return _ok(data={
        'list': serializer.data,
        'total': total,
        'page': page,
        'size': size,
        'parsed': parsed,
    })


# ---------------------------------------------------------------------------
# v1.6 —— MCP + ReAct Agent 对话（#28 #29）
# ---------------------------------------------------------------------------


def _validate_agent_body(body) -> tuple[Optional[str], Optional[list], Optional[Response]]:
    """校验 message / history，返回 (message, history, 错误响应)。"""
    message = body.get('message')
    if not message or not isinstance(message, str):
        return None, None, _err(CODE_BAD_REQUEST, 'message 字段缺失或非字符串', HTTP_400)
    if not (1 <= len(message) <= MAX_MESSAGE_LEN):
        return None, None, _err(CODE_BAD_REQUEST, f'message 长度需 1–{MAX_MESSAGE_LEN} 字符', HTTP_400)

    history = body.get('history') or []
    if not isinstance(history, list) or len(history) > MAX_HISTORY_ROUNDS * 2:
        return None, None, _err(CODE_BAD_REQUEST, f'history 需为数组，最多 {MAX_HISTORY_ROUNDS} 轮', HTTP_400)
    for item in history:
        if not isinstance(item, dict):
            return None, None, _err(CODE_BAD_REQUEST, 'history 元素需为对象', HTTP_400)
        role = item.get('role')
        content = item.get('content')
        if role not in ('user', 'assistant') or not isinstance(content, str):
            return None, None, _err(
                CODE_BAD_REQUEST, 'history 元素需含 role(user|assistant) + content 字符串', HTTP_400
            )
    return message, history, None


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def ai_chat_ask(request) -> Response:
    """POST /api/v1/ai/chat/ask —— Agent 单轮问答（会自己调 MCP 工具查库）。"""
    if not _check_rate_limit(request.user.pk):
        return _err(CODE_RATE_LIMIT, f'限流：每用户每分钟 {RATE_LIMIT_PER_MIN} 次', HTTP_429)

    message, history, error = _validate_agent_body(request.data or {})
    if error:
        return error

    from . import agent  # 延迟导入：避免启动 / 跑测试时就加载 langchain

    authorization = request.META.get('HTTP_AUTHORIZATION', '')
    try:
        result = asyncio.run(agent.ask(message, history, authorization))
    except agent.AgentUnavailable as exc:
        return _err(CODE_AI_UNAVAILABLE, str(exc), HTTP_503)

    return _ok(data=result)


def _event_stream(message: str, history: list, authorization: str):
    """把异步的 Agent 事件流桥接成同步生成器。

    为什么不用 async view：DRF 的 @api_view 不支持 async 视图，
    而 Django 的 StreamingHttpResponse 在 WSGI（runserver）下只接受同步生成器。
    这里用「后台线程跑 asyncio + 队列转发」的方式，runserver 和 uvicorn 都能用。
    """
    from . import agent

    chunks: queue.Queue = queue.Queue(maxsize=200)

    def _worker():
        async def _run():
            async for item in agent.stream_ask(message, history, authorization):
                chunks.put(item)

        try:
            asyncio.run(_run())
        except Exception:  # noqa: BLE001
            logger.exception('[AI] SSE 后台线程异常')
            chunks.put('data: {"type": "error", "message": "对话处理失败，请查看后端日志"}\n\n')
        finally:
            chunks.put(None)

    threading.Thread(target=_worker, daemon=True).start()
    while True:
        item = chunks.get()
        if item is None:
            break
        yield item


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def ai_chat_stream(request):
    """POST /api/v1/ai/chat/stream —— SSE 流式对话。

    事件：status / tool_start / tool_end / token / done / error
    鉴权失败、参数非法、限流这类「还没开始流」的错误仍返回普通 JSON + 对应状态码，
    前端按响应头 content-type 区分；流开始之后的错误走 error 事件。
    """
    if not _check_rate_limit(request.user.pk):
        return _err(CODE_RATE_LIMIT, f'限流：每用户每分钟 {RATE_LIMIT_PER_MIN} 次', HTTP_429)

    message, history, error = _validate_agent_body(request.data or {})
    if error:
        return error

    authorization = request.META.get('HTTP_AUTHORIZATION', '')
    response = StreamingHttpResponse(
        _event_stream(message, history, authorization),
        content_type='text/event-stream',
    )
    response['Cache-Control'] = 'no-cache'
    response['X-Accel-Buffering'] = 'no'   # 关掉 nginx / vite 代理缓冲
    return response
