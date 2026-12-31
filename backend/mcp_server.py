"""诗词平台 MCP 工具服务（FastMCP，streamable-http）

独立进程运行，与 Django 主服务解耦：

    cd backend
    .\\venv\\Scripts\\python.exe mcp_server.py

默认监听 127.0.0.1:8100，路径 /mcp，供 Django 侧的 Agent 通过
langchain-mcp-adapters 的 MultiServerMCPClient 调用。

设计要点
--------
1. **只读**：本文件只做查询，不新增、不修改、不删除任何数据。
2. **复用 ORM**：`django.setup()` 之后直接用 poems / poets 的模型，
   查询仍走 ORM filter，不拼 SQL（与主项目红线一致）。
3. **身份来自 JWT**：从 MCP 请求头 `Authorization` 解析并验签，
   不接收调用方传入的 user_id —— 模型无法通过参数切换身份。
4. **失败返回 error 而不是抛异常**：工具结果里带 error 字段，
   提示词要求模型如实说明「查询失败」，不能解释成「库里没有」。
5. **ORM 一律进线程**：MCP 工具跑在 async 上下文，Django 的同步 ORM
   直接调用会抛 SynchronousOnlyOperation，所有 DB 操作都包在 sync_to_async 里。
"""
from __future__ import annotations

import logging
import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'poetry_platform.settings')

import django  # noqa: E402

django.setup()

import jwt  # noqa: E402
from asgiref.sync import sync_to_async  # noqa: E402
from django.conf import settings  # noqa: E402
from django.contrib.auth import get_user_model  # noqa: E402
from django.db import close_old_connections  # noqa: E402
from mcp.server.fastmcp import Context, FastMCP  # noqa: E402
from mcp.server.transport_security import TransportSecuritySettings  # noqa: E402

logger = logging.getLogger('mcp_server')
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s %(levelname)s [%(name)s] %(message)s',
)

MAX_ITEMS = 10          # 一次检索最多返回多少首，避免 prompt 过长
SNIPPET_LEN = 80        # 列表里正文摘要长度

mcp = FastMCP(
    'poetry-tools',
    host=settings.MCP_HOST,
    port=settings.MCP_PORT,
    streamable_http_path=settings.MCP_PATH,
    # 本机演示用明文 HTTP，关闭 Host 头校验，避免 127.0.0.1:8100 被拒
    transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
    # 每个请求独立，不在服务端保存会话，Django 侧按请求建 Client 即可
    stateless_http=True,
    log_level='INFO',
)


# ---------------------------------------------------------------------------
# 身份校验：从 MCP 请求头取 JWT（同步实现，在线程里跑）
# ---------------------------------------------------------------------------

def _request_headers(ctx: Context) -> dict:
    request = getattr(ctx.request_context, 'request', None)
    return dict(getattr(request, 'headers', None) or {})


def _resolve_user(headers: dict):
    """校验 JWT 并取出用户。返回 (user, None) 或 (None, 错误说明)。

    MCP 服务不接收 user_id 参数：身份只能来自这次请求携带的令牌，
    模型无法通过编造参数越权查别人的数据。
    """
    auth = headers.get('authorization') or headers.get('Authorization') or ''
    if not auth.lower().startswith('bearer '):
        return None, '缺少登录凭证，请先登录后再使用 AI 助手'

    token = auth[7:].strip()
    try:
        payload = jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        return None, '登录已过期，请重新登录'
    except jwt.InvalidTokenError:
        return None, '无效的登录凭证'

    User = get_user_model()
    try:
        user = User.objects.select_related('profile').get(pk=payload.get('user_id'))
    except (User.DoesNotExist, ValueError, TypeError):
        return None, '账号不存在'

    profile = getattr(user, 'profile', None)
    if profile is None:
        return None, '用户资料缺失'
    if not user.is_active or profile.status == 'DISABLED':
        return None, '账号已被禁用'
    return user, None


async def _require_user(ctx: Context):
    return await sync_to_async(_resolve_user, thread_sensitive=True)(_request_headers(ctx))


# ---------------------------------------------------------------------------
# 各工具的同步实现（全部只读，返回 dict）
# ---------------------------------------------------------------------------

def _poem_brief(poem) -> dict:
    return {
        'poem_id': poem.pk,
        'title': poem.title,
        'poet': poem.poet.name if poem.poet else '佚名',
        'dynasty': poem.dynasty or '',
        'tags': poem.tags or [],
        'snippet': (poem.content or '')[:SNIPPET_LEN].replace('\n', ' '),
    }


def _search_poems_sync(keyword: str, poet_name: str, dynasty: str, tag: str, limit: int) -> dict:
    from django.db.models import Q

    from poems.models import Poem

    queryset = Poem.objects.select_related('poet').all()
    if keyword:
        queryset = queryset.filter(Q(title__icontains=keyword) | Q(content__icontains=keyword))
    if poet_name:
        queryset = queryset.filter(poet__name__icontains=poet_name)
    if dynasty:
        queryset = queryset.filter(dynasty=dynasty)
    if tag:
        queryset = queryset.filter(tags__contains=[tag])

    size = max(1, min(int(limit or 5), MAX_ITEMS))
    items = [_poem_brief(poem) for poem in queryset[:size]]
    return {
        'items': items,
        'count': len(items),
        'note': f'count 只是本次返回条数（上限 {size}），不是平台诗词总数；总数请用 get_platform_stats',
    }


def _get_poem_detail_sync(poem_id: int) -> dict:
    from poems.models import Poem

    poem = Poem.objects.select_related('poet').filter(pk=poem_id).first()
    if poem is None:
        return {'error': f'诗词 {poem_id} 不存在', 'item': {}}
    return {
        'item': {
            'poem_id': poem.pk,
            'title': poem.title,
            'poet': poem.poet.name if poem.poet else '佚名',
            'dynasty': poem.dynasty or '',
            'content': poem.content or '',
            'translation': poem.translation or '',
            'appreciation': poem.appreciation or '',
            'tags': poem.tags or [],
        }
    }


def _platform_stats_sync() -> dict:
    from poems.models import Poem
    from poets.models import Poet

    dynasties = list(
        Poem.objects.exclude(dynasty='')
        .values_list('dynasty', flat=True)
        .distinct()
        .order_by('dynasty')
    )
    return {
        'poem_count': Poem.objects.count(),
        'poet_count': Poet.objects.count(),
        'dynasties': dynasties,
        'main_poets': list(Poet.objects.values_list('name', flat=True)[:15]),
    }


def _poet_timeline_sync(poet_name: str) -> dict:
    from poets.models import Poet

    poet = Poet.objects.filter(name__icontains=poet_name).first()
    if poet is None:
        return {'error': f'平台内没有找到诗人「{poet_name}」', 'events': []}
    events = [
        {'year': event.year, 'title': event.title, 'description': event.description}
        for event in poet.events.all()[:20]
    ]
    return {
        'poet': {
            'name': poet.name,
            'dynasty': poet.dynasty,
            'birth_year': poet.birth_year,
            'death_year': poet.death_year,
            'bio': poet.bio,
        },
        'events': events,
    }


def _search_docs_sync(query: str, top_k: int) -> dict:
    """资料库语义检索（RAG）。实现放在 knowledge.services，与后台管理共用一套。"""
    from knowledge import services

    return services.search_docs(query, top_k)


async def _run(fn, *args, fallback: dict) -> dict:
    """在线程里执行一次只读查询，统一兜住异常与连接清理。"""
    try:
        close_old_connections()
        return await sync_to_async(fn, thread_sensitive=True)(*args)
    except Exception as exc:  # noqa: BLE001
        logger.exception('[MCP] %s 执行失败', getattr(fn, '__name__', fn))
        return {'error': f'查询失败：{exc}', **fallback}
    finally:
        await sync_to_async(close_old_connections, thread_sensitive=True)()


# ---------------------------------------------------------------------------
# 工具 1：按条件检索诗词
# ---------------------------------------------------------------------------

@mcp.tool()
async def search_poems(
    ctx: Context,
    keyword: str = '',
    poet_name: str = '',
    dynasty: str = '',
    tag: str = '',
    limit: int = 5,
) -> dict:
    """按条件检索本平台诗词库，返回符合条件的诗词摘要列表。

    keyword   标题或正文中出现的关键词，可留空
    poet_name 诗人姓名，如「李白」，可留空
    dynasty   朝代标准名，如「唐」「宋」，可留空
    tag       标签，如「送别」「思乡」，可留空
    limit     返回条数，1-10，默认 5

    成功返回 items 和 count；items 每项含 poem_id、title、poet、dynasty、
    tags 和 snippet（正文前 80 字）。需要全文时再用 poem_id 调 get_poem_detail。
    返回含 error 表示查询失败，不能解释为「平台没有数据」。
    """
    _user, err = await _require_user(ctx)
    if err:
        return {'error': err, 'items': []}
    return await _run(
        _search_poems_sync,
        keyword or '',
        poet_name or '',
        dynasty or '',
        tag or '',
        limit,
        fallback={'items': []},
    )


# ---------------------------------------------------------------------------
# 工具 2：取单首诗词全文
# ---------------------------------------------------------------------------

@mcp.tool()
async def get_poem_detail(ctx: Context, poem_id: int) -> dict:
    """按 poem_id 取单首诗词的完整信息。

    返回 item，含 title、poet、dynasty、content（全文）、translation（译文）、
    appreciation（赏析）、tags。poem_id 不存在时返回 error 与空 item。
    """
    _user, err = await _require_user(ctx)
    if err:
        return {'error': err, 'item': {}}
    return await _run(_get_poem_detail_sync, poem_id, fallback={'item': {}})


# ---------------------------------------------------------------------------
# 工具 3：平台数据概览
# ---------------------------------------------------------------------------

@mcp.tool()
async def get_platform_stats(ctx: Context) -> dict:
    """查询本平台诗词库的整体情况：诗词总数、诗人总数、覆盖朝代、主要诗人。

    用于回答「你们平台有多少首诗」「有哪些诗人」「覆盖哪些朝代」这类统计问题。
    这些数字必须来自本工具，不要凭印象编造。
    """
    _user, err = await _require_user(ctx)
    if err:
        return {'error': err}
    return await _run(_platform_stats_sync, fallback={})


# ---------------------------------------------------------------------------
# 工具 4：诗人生平时间线
# ---------------------------------------------------------------------------

@mcp.tool()
async def get_poet_timeline(ctx: Context, poet_name: str) -> dict:
    """查询某位诗人的档案与生平事件时间线。

    参数 poet_name 为诗人姓名，如「杜甫」。返回 poet（姓名、朝代、生卒年、简介）
    和 events（按年份升序的事件列表，每项含 year、title、description）。
    查不到该诗人时返回 error。
    """
    _user, err = await _require_user(ctx)
    if err:
        return {'error': err, 'events': []}
    return await _run(_poet_timeline_sync, poet_name or '', fallback={'events': []})


@mcp.tool()
async def search_course_docs(ctx: Context, query: str, top_k: int = 4) -> dict:
    """在平台「学习资料库」里做语义检索（RAG），返回相关片段与来源文件名。

    query  要查的内容，用自然语言描述即可，例如「李白的浪漫主义风格」
    top_k  返回片段数，1-8，默认 4

    适用场景：资料里才有的知识（课程讲义、赏析文章、诗人年谱等），
    例如「讲义里怎么讲王维的诗中有画」「关于宋词豪放派的资料说了什么」。

    返回 items，每项含 source（来源文件名）、title（资料标题）、
    content（命中片段原文）、score（相关度 0-1）、chunk_index。
    回答时必须标注来源文件名。返回 error 表示检索失败（向量服务未启动等），
    不能解释成「资料库里没有」；items 为空才是真的没有相关资料。
    """
    _user, err = await _require_user(ctx)
    if err:
        return {'error': err, 'items': []}

    query = (query or '').strip()
    if not query:
        return {'error': '检索内容不能为空', 'items': []}

    from knowledge.services import DocumentError, RagUnavailable

    try:
        return await sync_to_async(_search_docs_sync, thread_sensitive=True)(query, top_k)
    except RagUnavailable as exc:
        logger.warning('[MCP] search_course_docs 不可用：%s', exc)
        return {'error': f'资料检索暂不可用：{exc}', 'items': []}
    except DocumentError as exc:
        return {'error': str(exc), 'items': []}
    except Exception as exc:  # noqa: BLE001
        logger.exception('[MCP] search_course_docs 执行失败')
        return {'error': f'资料检索失败：{exc}', 'items': []}


if __name__ == '__main__':
    logger.info('[MCP] 启动 poetry-tools @ http://%s:%s%s',
                settings.MCP_HOST, settings.MCP_PORT, settings.MCP_PATH)
    mcp.run(transport='streamable-http')
