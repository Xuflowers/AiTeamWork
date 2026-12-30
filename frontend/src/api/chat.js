/**
 * v1.6 —— MCP + ReAct Agent 流式对话（SSE）
 *
 * 为什么不用 axios：axios 在浏览器端拿不到增量响应体，
 * 必须用 fetch + ReadableStream 手动读 `data: {...}` 分块。
 *
 * 后端事件（backend/ai/agent.py）：
 *   status      {message}          过程提示
 *   tool_start  {name}             开始调用某个 MCP 工具
 *   tool_end    {name}             工具返回
 *   token       {content}          正文增量
 *   done        {answer, tools_used}
 *   error       {message}          流开始之后的错误
 *
 * 鉴权失败 / 参数非法 / 限流这三类"还没开始流"的错误，
 * 后端返回普通 JSON + 对应状态码，这里按 content-type 分流。
 */
import { useUserStore } from '@/stores/user'

/** 工具名 → 中文动作，界面上不要直接显示 search_poems */
export const TOOL_LABELS = {
  search_poems: '检索诗词库',
  get_poem_detail: '读取诗词详情',
  get_platform_stats: '统计平台数据',
  get_poet_timeline: '查询诗人生平',
}

export function toolLabel(name) {
  return TOOL_LABELS[name] || name || '调用工具'
}

/**
 * 发起一次流式提问。
 *
 * @param {object}   options
 * @param {string}   options.message   本次提问
 * @param {Array}    options.history   历史消息 [{role, content}]
 * @param {number}   [options.poemId]  当前学习中的诗词（可选）
 * @param {Function} options.onEvent   收到每个事件时回调 (event) => void
 * @param {AbortSignal} [options.signal]
 * @returns {Promise<{answer: string, toolsUsed: string[]}>}
 */
export async function streamChat({ message, history = [], poemId, onEvent, signal }) {
  const userStore = useUserStore()
  const headers = { 'Content-Type': 'application/json' }
  if (userStore.token) headers.Authorization = `Bearer ${userStore.token}`

  const response = await fetch('/api/v1/chat/stream', {
    method: 'POST',
    headers,
    body: JSON.stringify({ message, history, poem_id: poemId }),
    signal,
  })

  // 没开始流就失败：读普通 JSON，把 message / code 抛出去
  const contentType = response.headers.get('content-type') || ''
  if (!response.ok || !contentType.includes('text/event-stream')) {
    let detail = `请求失败（HTTP ${response.status}）`
    let code
    try {
      const payload = await response.json()
      if (payload?.message) detail = payload.message
      code = payload?.code
    } catch {
      // 响应体不是 JSON，保留默认提示
    }
    const error = new Error(detail)
    error.code = code
    error.fromStream = true
    throw error
  }

  const reader = response.body.getReader()
  const decoder = new TextDecoder('utf-8')
  let buffer = ''
  let answer = ''
  let toolsUsed = []
  let finished = false

  const handleChunk = (raw) => {
    const line = raw.trim()
    if (!line.startsWith('data:')) return
    let event
    try {
      event = JSON.parse(line.slice(5).trim())
    } catch {
      return
    }
    if (event.type === 'token') {
      answer += event.content || ''
    } else if (event.type === 'done') {
      answer = event.answer ?? answer
      toolsUsed = event.tools_used || toolsUsed
      finished = true
    } else if (event.type === 'error') {
      const error = new Error(event.message || '对话处理失败')
      error.fromStream = true
      throw error
    }
    onEvent?.(event)
  }

  while (true) {
    const { value, done } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    // SSE 以空行分隔事件，兼容 \r\n
    let boundary = buffer.search(/\r?\n\r?\n/)
    while (boundary !== -1) {
      const raw = buffer.slice(0, boundary)
      buffer = buffer.slice(boundary + (buffer[boundary] === '\r' ? 4 : 2))
      handleChunk(raw)
      boundary = buffer.search(/\r?\n\r?\n/)
    }
  }
  if (buffer.trim()) handleChunk(buffer)

  if (!finished) {
    const error = new Error('连接中断，未收到完整回答，请重试')
    error.fromStream = true
    throw error
  }
  return { answer, toolsUsed }
}
