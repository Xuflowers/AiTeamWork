"""v1.6 —— ReAct Agent 对话（MCP 工具 + 流式事件）

与 v1.5 的 `client.call_llm()` 的区别：
- 旧链路：后端查好诗词 → 拼进 system prompt → 一次性调模型；
- 新链路：把「查什么」交给模型决定，模型通过 MCP 工具自己查库，再据结果回答。

三条既有红线仍然成立：
1. 不拼 SQL —— 工具内部只走 ORM filter（见 backend/mcp_server.py）；
2. Key 缺失/上游异常 → 抛 `AgentUnavailable`，由 views 返回 50301，不返回 500；
3. 超时与步数受限 —— ChatOpenAI 用 AI_TIMEOUT，图执行用 AGENT_RECURSION_LIMIT。

本模块不import views，避免循环依赖；限流仍在 views 侧做。
"""
from __future__ import annotations

import json
import logging
from typing import AsyncIterator

from django.conf import settings
from langchain.agents import create_agent
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_openai import ChatOpenAI
from langgraph.errors import GraphRecursionError

logger = logging.getLogger(__name__)


class AgentUnavailable(Exception):
    """AI 不可用（Key 缺失 / MCP 挂掉 / 上游报错）。

    views 捕获后统一返回 50301，与 v1.5 的降级口径保持一致。
    """


SYSTEM_PROMPT = """你是「古诗词学习平台」的 AI 助手，用中文回答，面向中学生。

可用工具（都必须在本轮真实调用，不能凭记忆编造平台数据）：
- search_poems：按关键词/诗人/朝代/标签检索本平台诗词；
- get_poem_detail：按 poem_id 取某首诗的全文、译文、赏析；
- get_platform_stats：取平台诗词总数、诗人总数、朝代与主要诗人；
- get_poet_timeline：取某位诗人的档案与生平事件时间线；
- search_course_docs：在平台「学习资料库」里语义检索讲义、赏析文章等资料片段。

回答规则：
1. 涉及「本平台有哪些诗 / 有多少 / 某位诗人写了什么」时，必须调用工具，
   只依据本轮工具返回的数据回答，不要用模型自己的知识冒充平台数据。
2. 问数量（多少首诗、多少位诗人）只能引用 get_platform_stats 的 poem_count /
   poet_count 字段。search_poems 返回的 count 是本次检索条数、受 limit 限制，
   绝不能当成平台总数，也不要用「XXX 有 5 首诗」这种由 limit 推出来的说法。
3. 涉及资料类问题（「讲义里怎么说」「资料里有没有讲」「背景知识/赏析文章」）时，
   必须先调用 search_course_docs 检索，再依据返回片段回答，并在回答末尾标注
   「来源：文件名」（多个来源依次列出）。只使用片段里出现的内容，不要补充片段
   之外的诗句或事实；不得用记忆中的资料冒充平台资料库内容。
4. search_course_docs 返回 items 为空时，才能说「资料库里暂时没有相关资料」；
   返回 error 表示检索失败，应如实说明失败原因，不能说成「资料库里没有」。
5. 工具结果含 error 表示查询失败，应如实说明失败原因，
   不能说成「平台里没有」，也不能编造内容填空。
6. 工具正常返回但列表为空时，才可以说明「平台内没有找到符合条件的诗词」。
7. 引用原文时保持诗句准确；需要译文或赏析时先取详情再解释。
8. 与古诗词无关的闲聊直接回答；没有工具能支撑的实时信息，说明无法查询。
9. 回答简洁，分点列出时不超过 5 点；引用诗词请写成《标题》——作者（朝代）。
"""


def _api_key() -> str:
    """LLM_API_KEY 优先，留空时回落 AI_API_KEY（兼容已有 .env）。"""
    return (settings.LLM_API_KEY or settings.AI_API_KEY or '').strip()


def _build_model() -> ChatOpenAI:
    """创建对话模型客户端（此时还没发请求）。"""
    api_key = _api_key()
    if not api_key:
        raise AgentUnavailable('未配置 AI_API_KEY，AI 助手暂不可用')

    return ChatOpenAI(
        model=settings.LLM_MODEL_NAME,
        base_url=settings.LLM_BASE_URL,
        api_key=api_key,
        temperature=settings.LLM_TEMPERATURE,
        timeout=settings.AI_TIMEOUT,
        max_retries=0,  # 重试交给上层判空降级，避免一次提问等两倍超时
    )


def _flatten_tool_content(result):
    """把 MCP 返回的内容块列表压成纯文本。

    langchain-mcp-adapters 会把工具结果包成 [{'type': 'text', 'text': ...}]
    的内容块列表，而智谱的 OpenAI 兼容接口不认这种结构，模型会当作没拿到数据
    （表现为「无法获取」，或直接用记忆瞎编数字）。这里统一转成字符串。
    """
    if isinstance(result, str):
        return result
    if isinstance(result, list):
        parts = []
        for block in result:
            if isinstance(block, dict):
                parts.append(str(block.get('text', block)))
            else:
                parts.append(str(block))
        return '\n'.join(part for part in parts if part)
    return str(result)


def _wrap_tool_output(tool):
    """给工具套一层输出转换，保证回传给模型的是纯文本。"""
    original = getattr(tool, 'coroutine', None)
    if original is None:
        return tool

    # MCP 适配器默认 content_and_artifact，arun 已返回 (内容, 原始结果) 二元组
    needs_artifact = getattr(tool, 'response_format', 'content') == 'content_and_artifact'

    async def _wrapped(*args, **kwargs):
        result = await original(*args, **kwargs)
        if isinstance(result, tuple) and len(result) == 2:
            content, artifact = result
            return (_flatten_tool_content(content), artifact)
        text = _flatten_tool_content(result)
        return (text, result) if needs_artifact else text

    try:
        tool.coroutine = _wrapped
    except (AttributeError, ValueError):
        logger.warning('[AI] 工具 %s 输出未转换，可能影响模型读取结果', getattr(tool, 'name', '?'))
    return tool


async def _load_mcp_tools(authorization: str):
    """加载绑定本次请求 JWT 的 MCP 工具。

    每次请求都新建 Client：工具依赖 Authorization 头，
    不能把绑定了某个用户的工具放进全局复用。
    """
    client = MultiServerMCPClient(
        {
            settings.MCP_SERVER_NAME: {
                'transport': 'streamable_http',
                'url': f'http://{settings.MCP_HOST}:{settings.MCP_PORT}{settings.MCP_PATH}',
                'headers': {'Authorization': authorization},
                'timeout': settings.MCP_TIMEOUT,
            }
        }
    )
    try:
        tools = await client.get_tools(server_name=settings.MCP_SERVER_NAME)
    except Exception as exc:  # noqa: BLE001
        logger.exception('[AI] 加载 MCP 工具失败')
        raise AgentUnavailable('诗词工具服务未启动，请先运行 python mcp_server.py') from exc

    if not tools:
        raise AgentUnavailable('MCP 没有返回可用工具，请检查 mcp_server.py 日志')
    return [_wrap_tool_output(tool) for tool in tools]


def _normalize_history(history) -> list[dict]:
    """把前端传来的 history 收敛成 {role, content} 列表。

    非法元素直接丢弃而不是报错：这是一段辅助上下文，
    为了它整轮失败不值得。
    """
    if not isinstance(history, list):
        return []
    cleaned = []
    for item in history[-20:]:
        if not isinstance(item, dict):
            continue
        role = item.get('role')
        content = item.get('content')
        if role not in ('user', 'assistant') or not isinstance(content, str) or not content.strip():
            continue
        cleaned.append({'role': role, 'content': content})
    return cleaned


def _build_messages(history: list[dict], question: str) -> list[BaseMessage]:
    message_types = {'user': HumanMessage, 'assistant': AIMessage}
    messages = [message_types[item['role']](content=item['content']) for item in history]
    return [*messages, HumanMessage(content=question)]


def _read_result(messages: list[BaseMessage]) -> dict:
    """从本轮新增消息里取最终回答与工具名，格式 {answer, tools_used}。"""
    last = messages[-1] if messages else None
    if not isinstance(last, AIMessage) or last.tool_calls:
        raise AgentUnavailable('助手没有生成最终回答，请重新提问')

    answer = last.text.strip() if hasattr(last, 'text') else str(last.content).strip()
    if not answer:
        raise AgentUnavailable('助手没有生成最终回答，请重新提问')

    tools_used = list(
        dict.fromkeys(
            call['name']
            for message in messages
            if isinstance(message, AIMessage)
            for call in (message.tool_calls or [])
        )
    )
    return {'answer': answer, 'tools_used': tools_used}


async def ask(question: str, history: list[dict], authorization: str) -> dict:
    """一次完整的 Agent 提问（非流式），返回 {answer, tools_used}。"""
    model = _build_model()
    tools = await _load_mcp_tools(authorization)
    agent = create_agent(model, tools, system_prompt=SYSTEM_PROMPT)
    input_messages = _build_messages(_normalize_history(history), question)

    try:
        result = await agent.ainvoke(
            {'messages': input_messages},
            config={'recursion_limit': settings.AGENT_RECURSION_LIMIT},
        )
    except GraphRecursionError as exc:
        logger.warning('[AI] Agent 执行步数超限')
        raise AgentUnavailable('本次问题需要太多步骤，请缩小范围后重试') from exc
    except Exception as exc:  # noqa: BLE001
        logger.exception('[AI] Agent 执行失败')
        raise AgentUnavailable('模型调用失败，请稍后重试') from exc

    return _read_result(result['messages'][len(input_messages):])


def _sse(event_type: str, data: dict) -> str:
    """编码成一条 SSE 消息（单行 data: JSON + 空行结尾）。"""
    payload = json.dumps({'type': event_type, **data}, ensure_ascii=False)
    return f'data: {payload}\n\n'


def _text_of(chunk) -> str:
    """兼容字符串正文与文本块列表两种 chunk 形态。"""
    if chunk is None:
        return ''
    text = getattr(chunk, 'text', None)
    if isinstance(text, str) and text:
        return text
    content = getattr(chunk, 'content', '')
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return ''.join(
            block.get('text', '') if isinstance(block, dict) else str(block) for block in content
        )
    return ''


async def stream_ask(
    question: str,
    history: list[dict],
    authorization: str,
) -> AsyncIterator[str]:
    """执行 Agent 并把过程编码成 SSE 事件流。

    事件类型与课程约定一致：
      status / tool_start / tool_end / token / done / error
    """
    try:
        yield _sse('status', {'message': '正在加载诗词工具'})
        model = _build_model()
        tools = await _load_mcp_tools(authorization)
        agent = create_agent(
            model,
            tools,
            system_prompt=SYSTEM_PROMPT,
        )
        input_messages = _build_messages(_normalize_history(history), question)

        yield _sse('status', {'message': '正在思考'})
        model_messages: list[BaseMessage] = []
        tools_used: list[str] = []
        async for event in agent.astream_events(
            {'messages': input_messages},
            version='v2',
            config={'recursion_limit': settings.AGENT_RECURSION_LIMIT},
        ):
            kind = event.get('event')
            if kind == 'on_chat_model_stream':
                text = _text_of(event['data'].get('chunk'))
                if text:
                    yield _sse('token', {'content': text})
            elif kind == 'on_tool_start':
                name = event.get('name', '')
                if name and name not in tools_used:
                    tools_used.append(name)
                yield _sse('tool_start', {'name': name})
            elif kind == 'on_tool_end':
                yield _sse('tool_end', {'name': event.get('name', '')})
            elif kind == 'on_chat_model_end':
                output = event['data'].get('output')
                if output is not None:
                    model_messages.append(output)

        result = _read_result(model_messages)
        result['tools_used'] = tools_used
        yield _sse('done', result)
    except GraphRecursionError:
        logger.warning('[AI] 流式 Agent 执行步数超限')
        yield _sse('error', {'message': '本次问题需要太多步骤，请缩小范围后重试'})
    except AgentUnavailable as exc:
        logger.warning('[AI] 流式对话不可用：%s', exc)
        yield _sse('error', {'message': str(exc)})
    except Exception:  # noqa: BLE001
        logger.exception('[AI] 流式对话失败')
        yield _sse('error', {'message': '对话处理失败，请查看后端日志'})
