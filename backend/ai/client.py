"""
AI 智能助手 —— 大模型客户端封装

职责：把调大模型的 HTTP 细节藏起来，上层 views.py 只关心"拿到文本 or 拿到 None"。
严格遵循三条红线：
  ① 不允许在任何地方拼 SQL（本文件完全不碰 DB）
  ② API Key 走 settings.AI_API_KEY（从 .env 读，不入库），Key 缺失 = 返回 None
  ③ 超时 20s + 重试 1 次，上游报错不重试超过 1 次

降级策略：本模块**永远不抛异常**。任何错误（Key 缺失/超时/上游 5xx/上游 4xx）都统一返回 None，
由调用方（views.py）判断 None 后返回 50301。这是"优雅降级"的第一道防线。
"""

from __future__ import annotations

import logging
import time
from typing import Optional

import requests
from django.conf import settings

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# 内部工具
# ---------------------------------------------------------------------------

def _is_available() -> bool:
    """AI 服务是否可用（Key 非空）。"""
    return bool(settings.AI_API_KEY)


def get_model_name() -> str:
    """当前配置的模型名（供 views 回显给前端）。"""
    return settings.AI_MODEL


# ---------------------------------------------------------------------------
# 主入口
# ---------------------------------------------------------------------------

def call_llm(
    prompt: Optional[str] = None,
    context: Optional[str] = None,
    model: Optional[str] = None,
    *,
    messages: Optional[list[dict]] = None,
) -> Optional[str]:
    """
    调大模型获取回复。

    两种调用方式：
      方式 A（快捷）：call_llm(prompt='...', context='...')
        内部组装 messages = [system(context), user(prompt)]
      方式 B（完全控制）：call_llm(messages=[...])
        直接传入完整 messages 数组（chat 接口需要带 history）

    :return: AI 回复文本；任何异常/Key 缺失/超时 → **返回 None**
    """
    if not _is_available():
        logger.warning('[AI] AI_API_KEY 未配置，直接降级')
        return None

    if messages is None:
        # 方式 A：组装 messages
        messages = []
        if context:
            messages.append({'role': 'system', 'content': context})
        if prompt is not None:
            messages.append({'role': 'user', 'content': prompt})
    # 方式 B：直接用传入的 messages

    payload = {
        'model': model or settings.AI_MODEL,
        'messages': messages,
        'temperature': 0.7,
    }

    headers = {
        'Authorization': f'Bearer {settings.AI_API_KEY}',
        'Content-Type': 'application/json',
    }

    # 重试：总共 1 + AI_MAX_RETRY 次（上限 2），只对 5xx 重试，4xx 不重试
    max_attempts = 1 + min(settings.AI_MAX_RETRY, 1)
    last_error: Optional[Exception] = None

    for attempt in range(max_attempts):
        try:
            resp = requests.post(
                settings.AI_BASE_URL,
                headers=headers,
                json=payload,
                timeout=settings.AI_TIMEOUT,
            )

            if resp.status_code == 200:
                data = resp.json()
                text = data['choices'][0]['message']['content']
                logger.info('[AI] 请求成功，第 %d 次', attempt + 1)
                return text.strip()

            # 4xx：不重试（鉴权/参数错误重试没用）
            if 400 <= resp.status_code < 500:
                logger.error('[AI] 4xx 不重试: status=%d body=%s', resp.status_code, resp.text[:200])
                return None

            # 5xx：还有次数就重试
            last_error = RuntimeError(f'upstream {resp.status_code}: {resp.text[:200]}')
            logger.warning('[AI] 5xx，第 %d 次，准备重试: %s', attempt + 1, last_error)

        except requests.Timeout as exc:
            last_error = exc
            logger.warning('[AI] 超时（%ds），第 %d 次', settings.AI_TIMEOUT, attempt + 1)
            # 超时后只要还有次数就重试

        except requests.RequestException as exc:
            last_error = exc
            logger.error('[AI] 请求异常: %s', exc)
            return None  # DNS 错误/网络断/SSL 错，重试也没用，直接返回

    # 全部尝试耗尽
    logger.error('[AI] %d 次尝试后仍失败，降级: %s', max_attempts, last_error)
    return None
