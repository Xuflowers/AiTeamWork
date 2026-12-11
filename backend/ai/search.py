"""自然语言搜诗 —— AI 结构化输出 → 白名单校验 → ORM 过滤（SPEC §4.5 #25）

设计要点
--------
1. **AI 只输出 JSON，永远不进入 queryset。** 大模型返回的文本先解析成 dict，
   再逐字段走白名单；任何字段名不在白名单里就直接丢弃，不报错。
2. **字段值一律走 ORM 参数绑定。** 禁止 f-string / `%` 格式化 / `.raw()` / `.extra()`。
   本模块只有 `filter(field=value)` 一种形态，值永远是参数而非 SQL 片段。
3. **丢弃优于报错。** 类型不符（如 `tags` 不是数组）、值为空字符串、
   朝代号认不出来，都按「该条件不存在」处理，不阻断检索。

本模块只**读** `poems/views.py` 的筛选意图（同名字段、同样的 icontains 语义），
在自己的文件里重写一份等价 filter，不改动 poems app 的任何代码。
"""
from __future__ import annotations

import json
import logging
import re
from typing import Optional

from django.db.models import Q

from poems.models import Poem

logger = logging.getLogger(__name__)

# 白名单字段（超出即丢弃）
FIELD_DYNASTY = 'dynasty'
FIELD_POET_NAME = 'poet_name'
FIELD_TAGS = 'tags'
FIELD_TITLE_KEYWORD = 'title_keyword'
FIELD_KEYWORD = 'keyword'

WHITELIST_FIELDS = (
    FIELD_DYNASTY,
    FIELD_POET_NAME,
    FIELD_TAGS,
    FIELD_TITLE_KEYWORD,
    FIELD_KEYWORD,
)

# 单值字段长度上限，防止把整段文本当关键词塞进查询
MAX_FIELD_LEN = 50
MAX_TAGS = 5

# 朝代别名 → 标准值（与 poems 表的 choices 对齐）
_DYNASTY_ALIASES = {
    '唐代': '唐', '唐朝': '唐',
    '宋代': '宋', '宋朝': '宋',
    '汉代': '汉', '汉朝': '汉',
    '秦代': '秦', '秦朝': '秦',
    '隋代': '隋', '隋朝': '隋',
    '元代': '元', '元朝': '元',
    '明代': '明', '明朝': '明',
    '清代': '清', '清朝': '清',
    '魏晋': '魏晋十六国', '南北朝': '南北朝',
    '五代': '五代', '先秦': '先秦',
    '近现代': '近现代', '现代': '近现代',
}

# AI 回复里可能裹着 ```json``` 围栏或前后废话，用这个把第一个 JSON 对象抠出来
_JSON_OBJECT_RE = re.compile(r'\{.*\}', re.DOTALL)

SEARCH_SYSTEM_PROMPT = (
    '你是古诗词检索助手。把用户的自然语言检索意图翻译成 JSON 过滤条件。\n'
    '只允许以下 5 个字段，不要输出任何其他字段：\n'
    '  dynasty        字符串，朝代标准名（如 "唐"、"宋"）\n'
    '  poet_name      字符串，诗人姓名（如 "李白"）\n'
    '  tags           字符串数组，标签（如 ["送别"]）\n'
    '  title_keyword  字符串，标题关键词\n'
    '  keyword        字符串，标题或正文关键词\n'
    '值不确定的字段请省略或置 null，不要编造。\n'
    '只输出一个 JSON 对象，不要输出解释、不要输出 SQL、不要加代码围栏。\n'
    '示例：{"dynasty": "唐", "poet_name": "李白", "tags": ["送别"]}'
)


def _clean_text(value) -> Optional[str]:
    """把值规整成可用的短字符串；不可用返回 None。"""
    if not isinstance(value, str):
        return None
    text = value.strip()
    if not text or len(text) > MAX_FIELD_LEN:
        return None
    return text


def _normalize_dynasty(value) -> Optional[str]:
    """朝代别名折成标准值；认不出就原样返回（交给 filter 自然筛空）。"""
    text = _clean_text(value)
    if not text:
        return None
    return _DYNASTY_ALIASES.get(text, text)


def _clean_tags(value) -> Optional[list[str]]:
    """标签必须是字符串数组；非数组或全是脏值则丢弃。"""
    if not isinstance(value, list):
        return None
    tags = []
    for item in value:
        text = _clean_text(item)
        if text and text not in tags:
            tags.append(text)
        if len(tags) >= MAX_TAGS:
            break
    return tags or None


def parse_ai_response(raw: Optional[str]) -> dict:
    """把大模型返回的文本解析成**只含白名单字段**的 dict。

    解析失败、不是 JSON 对象、字段名不在白名单、类型不符——一律丢弃该字段。
    永远不会抛异常，最差返回空 dict（等于不加筛选条件）。
    """
    if not raw or not isinstance(raw, str):
        return {}

    # 先看第一个出现的 JSON 起始符：是 '[' 说明 AI 输出的是数组，整体拒绝，
    # 不能把数组里的某个对象抠出来当成检索条件。
    first_bracket = min(
        (pos for pos in (raw.find('{'), raw.find('[')) if pos >= 0),
        default=-1,
    )
    if first_bracket >= 0 and raw[first_bracket] == '[':
        logger.warning('[AI search] 回复是 JSON 数组，拒绝: %s', raw[:200])
        return {}

    match = _JSON_OBJECT_RE.search(raw)
    if not match:
        logger.warning('[AI search] 回复中没有 JSON 对象: %s', raw[:200])
        return {}

    try:
        data = json.loads(match.group(0))
    except (json.JSONDecodeError, ValueError):
        logger.warning('[AI search] JSON 解析失败: %s', raw[:200])
        return {}

    if not isinstance(data, dict):
        return {}

    parsed = {}

    dynasty = _normalize_dynasty(data.get(FIELD_DYNASTY))
    if dynasty:
        parsed[FIELD_DYNASTY] = dynasty

    poet_name = _clean_text(data.get(FIELD_POET_NAME))
    if poet_name:
        parsed[FIELD_POET_NAME] = poet_name

    tags = _clean_tags(data.get(FIELD_TAGS))
    if tags:
        parsed[FIELD_TAGS] = tags

    title_keyword = _clean_text(data.get(FIELD_TITLE_KEYWORD))
    if title_keyword:
        parsed[FIELD_TITLE_KEYWORD] = title_keyword

    keyword = _clean_text(data.get(FIELD_KEYWORD))
    if keyword:
        parsed[FIELD_KEYWORD] = keyword

    # 显式记一笔被丢弃的字段，便于排查 AI 乱输出
    dropped = [key for key in data if key not in WHITELIST_FIELDS]
    if dropped:
        logger.info('[AI search] 丢弃白名单外字段: %s', dropped)

    return parsed


def build_queryset(parsed: dict):
    """把已校验的过滤条件翻成 queryset。

    只有本函数接触 queryset，且只用 `filter(field=value)` —— 值永远是参数，
    不存在把 AI 输出拼进 SQL 的路径（红线①）。
    """
    queryset = Poem.objects.select_related('poet').all()

    if FIELD_DYNASTY in parsed:
        queryset = queryset.filter(dynasty=parsed[FIELD_DYNASTY])

    if FIELD_POET_NAME in parsed:
        queryset = queryset.filter(poet__name__icontains=parsed[FIELD_POET_NAME])

    for tag in parsed.get(FIELD_TAGS) or []:
        queryset = queryset.filter(tags__contains=[tag])

    if FIELD_TITLE_KEYWORD in parsed:
        queryset = queryset.filter(title__icontains=parsed[FIELD_TITLE_KEYWORD])

    if FIELD_KEYWORD in parsed:
        keyword = parsed[FIELD_KEYWORD]
        queryset = queryset.filter(
            Q(title__icontains=keyword) | Q(content__icontains=keyword)
        )

    return queryset


def parse_query(query: str) -> dict:
    """调大模型把自然语言翻成过滤条件；AI 不可用时返回 None（区别于空 dict）。"""
    from . import client

    reply = client.call_llm(prompt=query, context=SEARCH_SYSTEM_PROMPT)
    if reply is None:
        return None
    return parse_ai_response(reply)
