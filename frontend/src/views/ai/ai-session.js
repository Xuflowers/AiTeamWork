/**
 * v1.5 T2.2 —— AI 对话页的会话数据层
 *
 * 负责人：yefan123123｜模块：`frontend/src/views/ai/`（新增，不涉及他人目录）
 *
 * 为什么单独成文件：
 * - 会话的建/读/写、标题截断、时间分组、历史消息裁剪都是**纯逻辑**，与 DOM 无关。
 *   放在 .vue 里就没法脱离浏览器验证，也无法在沙箱里跑单测
 *   （本机 `npm run build` 因 esbuild spawn EPERM 跑不起来，只能靠纯函数测试补证据）。
 * - 页面只做编排，数据规则收敛到一处，后续换存储（后端接口 / IndexedDB）只改本文件。
 *
 * 持久化只用 localStorage，键名 `poetry-platform-ai-sessions` 前缀与 user store 一致。
 * 后端目前没有会话存储接口（SPEC §4.5 只有 #24 一次性带 history），
 * 所以会话列表是**本地会话**，换设备不同步 —— 界面上已注明，不假装是云端记录。
 */

/** localStorage 键名：与 `stores/user.js` 的 `poetry-platform-*` 前缀保持一致。 */
export const SESSIONS_KEY = 'poetry-platform-ai-sessions'

/** 最多保留多少个会话。超出时丢最旧的，避免 localStorage 被写满（5MB 上限）。 */
export const MAX_SESSIONS = 30

/** 单个会话最多保留多少条消息。超出时从最早的消息开始丢。 */
export const MAX_MESSAGES = 120

/**
 * 一次请求最多回传多少条历史消息。
 *
 * 后端 `backend/ai/views.py` 的 `MAX_HISTORY_ROUNDS = 10`，一轮 = user + assistant，
 * 所以上限是 20 条。前端先截断，避免把整段对话发过去被后端 400 打回。
 */
export const HISTORY_LIMIT = 20

/** 自动标题的最大字数（超出加省略号）。 */
export const TITLE_MAX = 18

/** 尚未起名的会话标题。页面用它判断「标题还没被第一句提问替换掉」。 */
export const DEFAULT_TITLE = '新的对话'

/**
 * 单条提问的字数上限，与后端 `backend/ai/views.py` 的 `MAX_MESSAGE_LEN = 2000` 对齐。
 * 前端先挡，避免用户敲完两千多字才收到 400。
 */
export const MAX_MESSAGE_LEN = 2000

let idSeed = 0

/**
 * 生成会话 / 消息 id。
 *
 * 优先用 `crypto.randomUUID`（HTTPS 与 localhost 都可用）；
 * 非安全上下文（比如用局域网 IP 打开 vite）里它是 undefined，退化成时间戳 + 自增序号，
 * 同一毫秒内连续建两个会话也不会撞号。
 */
export function createId(prefix = 's') {
  const cryptoObj = globalThis.crypto
  if (cryptoObj && typeof cryptoObj.randomUUID === 'function') {
    return `${prefix}-${cryptoObj.randomUUID()}`
  }
  idSeed += 1
  return `${prefix}-${Date.now().toString(36)}-${idSeed}`
}

function pad(n) {
  return String(n).padStart(2, '0')
}

/** 新建一个空会话。 */
export function createSession(now = Date.now()) {
  return {
    id: createId(),
    title: DEFAULT_TITLE,
    messages: [],
    poemId: null,
    createdAt: now,
    updatedAt: now,
  }
}

/** 新建一条消息。 */
export function createMessage(role, content, extra = {}) {
  return {
    id: createId('m'),
    role,
    content: String(content ?? ''),
    at: Date.now(),
    ...extra,
  }
}

/**
 * 用第一句用户提问做会话标题。
 *
 * 换行、连续空格先压平成一行 —— 用户粘贴多行问题时，列表里不能出现换行把行高顶开。
 * 空输入返回「新的对话」，不返回空串（空标题在列表里看起来像坏了）。
 */
export function titleFromText(text, max = TITLE_MAX) {
  const flat = String(text ?? '').replace(/\s+/g, ' ').trim()
  if (!flat) return DEFAULT_TITLE
  return flat.length > max ? `${flat.slice(0, max)}…` : flat
}

/** 会话列表里那一行灰色摘要：取最后一条消息，压平、截断。 */
export function previewOf(session, max = 34) {
  const messages = Array.isArray(session?.messages) ? session.messages : []
  for (let i = messages.length - 1; i >= 0; i -= 1) {
    const content = String(messages[i]?.content ?? '').replace(/\s+/g, ' ').trim()
    if (content) return content.length > max ? `${content.slice(0, max)}…` : content
  }
  return '还没有提问'
}

/** 列表右侧的时间：刚刚 / N 分钟前 / HH:MM / 昨天 / MM-DD。 */
export function formatSessionTime(ts, now = Date.now()) {
  const value = Number(ts)
  if (!value || Number.isNaN(new Date(value).getTime())) return ''
  const diff = now - value
  if (diff >= 0 && diff < 60 * 1000) return '刚刚'
  if (diff >= 0 && diff < 60 * 60 * 1000) return `${Math.floor(diff / (60 * 1000))} 分钟前`

  const date = new Date(value)
  const today = new Date(now)
  const sameDay = date.toDateString() === today.toDateString()
  if (sameDay) return `${pad(date.getHours())}:${pad(date.getMinutes())}`

  const yesterday = new Date(now)
  yesterday.setDate(yesterday.getDate() - 1)
  if (date.toDateString() === yesterday.toDateString()) return '昨天'

  return `${pad(date.getMonth() + 1)}-${pad(date.getDate())}`
}

/**
 * 按「今天 / 昨天 / 更早」分组，空组直接不出现。
 *
 * 分组基准是**会话的 updatedAt**（最后一次说话的时间），不是创建时间 ——
 * 昨天的会话今天继续聊，用户凭直觉会去「今天」里找。
 */
export function groupSessionsByDay(sessions, now = Date.now()) {
  const buckets = [
    { key: 'today', label: '今天', items: [] },
    { key: 'yesterday', label: '昨天', items: [] },
    { key: 'earlier', label: '更早', items: [] },
  ]
  const today = new Date(now)
  const yesterday = new Date(now)
  yesterday.setDate(yesterday.getDate() - 1)

  ;(Array.isArray(sessions) ? sessions : []).forEach((session) => {
    const date = new Date(Number(session?.updatedAt) || 0)
    let bucket = buckets[2]
    if (date.toDateString() === today.toDateString()) bucket = buckets[0]
    else if (date.toDateString() === yesterday.toDateString()) bucket = buckets[1]
    bucket.items.push(session)
  })

  return buckets.filter((bucket) => bucket.items.length > 0)
}

/** 按 updatedAt 倒序（最近聊过的在最上面）。返回副本，不改入参。 */
export function sortSessions(sessions) {
  return [...(Array.isArray(sessions) ? sessions : [])].sort(
    (a, b) => (Number(b?.updatedAt) || 0) - (Number(a?.updatedAt) || 0),
  )
}

/**
 * 刷新页面后应该先打开哪一段对话。
 *
 * 存储里的顺序是 updatedAt 倒序，所以 [0] 是最近动过的那段 —— 但它可能是个
 * 只点开、没说话的空会话（handleCreate 会建空会话）。落到空会话上，用户看到
 * 一片空白，会以为聊天记录丢了。因此优先选「有消息的最近一段」，都空才退回第一段。
 */
export function pickStartupSessionId(sessions) {
  const list = Array.isArray(sessions) ? sessions : []
  const spoken = list.find((item) => Array.isArray(item?.messages) && item.messages.length > 0)
  return spoken?.id || list[0]?.id || ''
}

function normalizeMessage(raw) {
  if (!raw || typeof raw !== 'object') return null
  const role = raw.role === 'assistant' ? 'assistant' : raw.role === 'user' ? 'user' : null
  if (!role) return null
  const content = String(raw.content ?? '')
  const model = raw.model ? String(raw.model) : ''
  const error = raw.error ? String(raw.error) : ''
  // 既没正文也没错误标记的消息没有展示价值，直接丢
  if (!content && !error) return null
  return {
    id: raw.id ? String(raw.id) : createId('m'),
    role,
    content,
    model,
    error,
    at: Number(raw.at) || Date.now(),
  }
}

function normalizeSession(raw) {
  if (!raw || typeof raw !== 'object' || !raw.id) return null
  const messages = (Array.isArray(raw.messages) ? raw.messages : [])
    .map(normalizeMessage)
    .filter(Boolean)
  const createdAt = Number(raw.createdAt) || Date.now()
  const updatedAt = Number(raw.updatedAt) || createdAt
  const poemId = Number(raw.poemId)
  return {
    id: String(raw.id),
    title: String(raw.title || '').trim() || DEFAULT_TITLE,
    messages: trimMessages(messages),
    poemId: Number.isInteger(poemId) && poemId > 0 ? poemId : null,
    createdAt,
    updatedAt,
  }
}

/**
 * 清洗从 localStorage 读回来的数据。
 *
 * 存储里的东西不可信：可能被旧版本写过、被用户手动改过、被别的脚本污染。
 * 这里逐条校验，坏数据丢弃而不是抛错 —— 抛错会让整个对话页白屏，
 * 而这些数据只是"聊天记录"，丢掉的代价远小于页面打不开。
 */
export function normalizeSessions(raw, now = Date.now()) {
  const list = (Array.isArray(raw) ? raw : [])
    .map(normalizeSession)
    .filter(Boolean)

  // 去重（同一 id 只留第一条），再按时间排序、截断
  const seen = new Set()
  const unique = []
  list.forEach((session) => {
    if (seen.has(session.id)) return
    seen.add(session.id)
    unique.push(session)
  })

  return sortSessions(unique).slice(0, MAX_SESSIONS).map((session) => ({
    ...session,
    // 持久化数据里的时间若在未来（改过系统时间），按当前时间算，列表不会一直显示「刚刚」
    updatedAt: Math.min(session.updatedAt, now),
    createdAt: Math.min(session.createdAt, now),
  }))
}

/** 只保留最后 max 条消息（从最早的丢）。 */
export function trimMessages(messages, max = MAX_MESSAGES) {
  const list = Array.isArray(messages) ? messages : []
  return list.length > max ? list.slice(list.length - max) : list
}

/**
 * 构造交给 #24 的 history。
 *
 * 调用方传入的应当是**不含本次提问**的消息数组 —— 本次提问走 `message` 字段，
 * 若也塞进 history，后端会把同一句话当成"上一条对话"再听一遍，
 * 模型容易顺着自己的话继续编（原 AIChat.vue 就是这样，本轮一并修掉）。
 *
 * 只带 role + content：后端校验只认这两个字段，多带的 id/at/model 会被忽略，
 * 没必要把体积送上网。
 */
export function buildHistory(messages, limit = HISTORY_LIMIT) {
  const list = (Array.isArray(messages) ? messages : []).filter(
    (msg) => (msg?.role === 'user' || msg?.role === 'assistant') && String(msg?.content ?? '').trim(),
  )
  return list.slice(-limit).map((msg) => ({ role: msg.role, content: msg.content }))
}

/**
 * 把请求错误翻译成给人看的一句话。
 *
 * 拦截器（`api/request.js`）已经弹过 ElMessage，所以页面**不再重复弹**，
 * 只把这句话挂在消息气泡里，让用户知道这条为什么是空的、要不要重试。
 *
 * 入参可能是两种形态：
 * - 业务错误：拦截器 reject 的是响应体 `{code, message, data}`（直接是对象）
 * - HTTP 错误：拦截器 reject 的是 axios error（`err.response.data` 才是响应体）
 */
export function describeChatError(err) {
  const body = err?.response?.data || err || {}
  const code = Number(body.code)
  const rawMessage = String(body.message || '')

  if (code === 50301) {
    return 'AI 助手暂不可用：密钥未配置或上游超时。稍后重试，不影响其他功能。'
  }
  if (code === 429 || /限流|too many|rate/i.test(rawMessage)) {
    return '提问太频繁了：每分钟最多 20 次，歇一会儿再问。'
  }
  if (code === 40001) {
    return rawMessage || '提问内容不合规，换个说法试试。'
  }
  // SSE 链路自己抛的错（工具服务没起、流中断等）：请求已经发出去了，
  // 不能再说「连不上后端」，直接把后端给的原因显示出来
  if (err?.fromStream) {
    return rawMessage || '对话中断了，请重试。'
  }
  if (!err?.response) {
    return '连不上后端服务，请确认后端已启动（默认 8000 端口）后重试。'
  }
  if (err?.response?.status >= 500) {
    return '服务端出错了，请稍后重试。'
  }
  return rawMessage || 'AI 没有应答，请再试一次。'
}

function resolveStorage(storage) {
  if (storage) return storage
  try {
    const local = globalThis.localStorage
    if (!local) return null
    // 真的写一次再删：某些浏览器（隐私模式 / 配额 0）localStorage 存在但写入抛错
    const probeKey = '__ai_session_probe__'
    local.setItem(probeKey, '1')
    local.removeItem(probeKey)
    return local
  } catch {
    return null
  }
}

/** 读会话列表。任何异常都退化成空数组，不阻塞页面。 */
export function loadSessions(storage, now = Date.now()) {
  const store = resolveStorage(storage)
  if (!store) return []
  try {
    const raw = store.getItem(SESSIONS_KEY)
    if (!raw) return []
    return normalizeSessions(JSON.parse(raw), now)
  } catch {
    return []
  }
}

/**
 * 写会话列表。
 *
 * @returns {boolean} 是否写成功。失败（配额满 / 隐私模式）时返回 false，由调用方决定是否提示。
 */
export function saveSessions(sessions, storage) {
  const store = resolveStorage(storage)
  if (!store) return false
  try {
    store.setItem(SESSIONS_KEY, JSON.stringify(sortSessions(sessions).slice(0, MAX_SESSIONS)))
    return true
  } catch {
    return false
  }
}
