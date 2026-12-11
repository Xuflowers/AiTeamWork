/**
 * v1.5 AI 智能助手 —— 接口封装（SPEC §4.2 接口 #24–#27 / §4.5 字段级定义）
 *
 * 负责人：Xuflowers
 * 后端对应：backend/ai/views.py｜路由 backend/ai/urls.py
 *
 * 统一走 request.js 的 axios 实例：baseURL '/api/v1'，
 * 响应拦截器已把 {code, message, data} 解包成 data 直接返回，
 * 所以调用方拿到的是 data 本身，**不要**再取 `.data`。
 *
 * 错误约定：AI_API_KEY 缺失 / 上游超时 / 上游报错时后端返回 HTTP 503 + 业务码 50301，
 * 拦截器已统一弹「AI 助手暂不可用」并 reject（不清登录态、不跳登录页）。
 * 调用方按需在 catch 里恢复按钮状态即可，无需再重复弹提示。
 *
 * 降级标记：本文件四个方法一律带 `aiRequest: true`。断网 / 连接被拒 / 前端超时时
 * 请求压根拿不到 HTTP 响应、没有业务码可用，`request.js` 靠这个显式标记认出 AI 请求，
 * 从而提示「AI 助手暂不可用」而**不解析请求路径**。标记由封装层负责，
 * 页面调用方无需关心；后端路由形态若有变动也不影响判定。
 */
import request from '@/api/request'

/** 每个方法都带上的降级标记（见文件头「降级标记」）。 */
const AI_REQUEST = { aiRequest: true }

/**
 * 大模型调用超时（毫秒）。
 *
 * request.js 里 axios 默认 `timeout: 10000`，而后端 `AI_TIMEOUT` 默认 20 秒。
 * 不覆盖会出现「后端还在算、前端已经超时」的假失败，用户看到的是莫名其妙的网络错误。
 * 这里取 25 秒 = 后端 20 秒 + 5 秒网络往返余量。
 *
 * 只给真正等大模型的两个方法用（#24 对话、#26 讲解）；
 * #25 检索与 #27 探测保持默认 10 秒 —— 前者只做一次条件解析，后者不调上游。
 *
 * 该模式原先散落在 ReviewPlay.vue 的讲解按钮里，v1.5 起由封装层默认带上，
 * 页面不必再各自记得写 `{ timeout: 25000 }`。
 */
const AI_CALL_TIMEOUT = 25000

/** 后端字段名是 snake_case，这里原样透传，不做大小写转换与推断。 */
function compact(fields) {
  // 只保留有值的字段：null / undefined 直接不带，保证发给后端的是最小字段集
  const body = {}
  Object.keys(fields).forEach((key) => {
    if (fields[key] !== undefined && fields[key] !== null) body[key] = fields[key]
  })
  return body
}

/**
 * #24 对话 —— POST /api/v1/ai/chat
 *
 * 多轮对话，可带诗词上下文与历史消息。后端单用户限流 20 次/分钟。
 *
 * @param {Object} payload
 * @param {string} payload.message              必填，用户输入，1–2000 字符
 * @param {number} [payload.poem_id]            可选，带上该诗词的标题/诗人/正文/译文/赏析作为上下文
 * @param {Array<{role: 'user'|'assistant', content: string}>} [payload.history]
 *        可选，历史消息。**封装层不做截断或改写**，「最多保留最近 10 轮」由后端把关。
 * @returns {Promise<{reply: string, model: string, usage: {prompt_tokens: number, completion_tokens: number}}>}
 */
export function aiChat(payload = {}) {
  const { message, poem_id, history } = payload
  return request.post('/ai/chat', compact({ message, poem_id, history }), {
    ...AI_REQUEST,
    timeout: AI_CALL_TIMEOUT,
  })
}

/**
 * #25 自然语言搜诗 —— POST /api/v1/ai/search
 *
 * ⚠️ **当前不可用：后端 #25 待 willow-yo 合入、暂不可用。**
 * `backend/ai/urls.py` 里 `path('search', ...)` 仍是注释状态，请求会 404。
 * 前端先按 SPEC §4.5 把封装形态定好，后端路由注册后无需改动本文件即可调通。
 *
 * 后端把自然语言解析成白名单过滤条件（dynasty / poet_name / tags / title_keyword / keyword），
 * 未识别字段丢弃并在 `parsed` 里置 null。AI 不可用时返回 50301，**不回退成关键字直搜**。
 *
 * 超时保持 request.js 默认 10 秒：本接口只调一次上游做条件解析，不生成正文。
 *
 * @param {Object} payload
 * @param {string} payload.query   必填，自然语言，如「李白写的送别诗」
 * @param {number} [payload.page]  可选，默认 1
 * @param {number} [payload.size]  可选，默认 20，上限 100
 * @returns {Promise<{list: Array, total: number, parsed: Object}>}
 */
export function aiSearch(payload = {}) {
  const { query, page, size } = payload
  return request.post('/ai/search', compact({ query, page, size }), { ...AI_REQUEST })
}

/**
 * #26 错题讲解 —— POST /api/v1/ai/explain
 *
 * 命中 `ai_explanations` 缓存时直接返回 `cached: true`，未命中才调大模型。
 * 缓存 key 是 `(poem_id, question_type)`，`your_answer` 不参与 key 也不落库，
 * 所以同一首诗同一题型第二次调用会命中缓存。
 *
 * @param {Object} payload
 * @param {number} payload.poem_id                     必填，诗词 id
 * @param {string} payload.question_type               必填，题型五选一：choice / judge / fill / match / arrange
 * @param {string} [payload.your_answer]               可选，用户当时的作答，只用于生成讲解
 * @returns {Promise<{poem_id: number, question_type: string, explanation: string, cached: boolean, model: string}>}
 */
export function aiExplain(payload = {}) {
  const { poem_id, question_type, your_answer } = payload
  return request.post('/ai/explain', compact({ poem_id, question_type, your_answer }), {
    ...AI_REQUEST,
    timeout: AI_CALL_TIMEOUT,
  })
}

/**
 * #27 AI 可用性探测 —— GET /api/v1/ai/status
 *
 * 无入参，永远返回 200（本接口自身不因上游异常而报错）。
 * 用途：进入页面先探一次，`available: false` 时隐藏或置灰 AI 入口，不硬调 #24/#25/#26 吃 503。
 *
 * ⚠️ **可用性判断只看 `available` 布尔值。**
 * `reason` 是给人看的描述性字符串、**不是枚举**（SPEC §4.5 已定），措辞会变。
 * 任何调用方都不得写 `if (reason === 'API key not configured')` 这类字符串比较 ——
 * 那会在文案微调时静默失效。`reason` 只用于日志或原样透传给用户看。
 *
 * 超时保持请求默认 10 秒。
 *
 * @returns {Promise<{available: boolean, model: string, reason: string|null}>}
 */
export function fetchAiStatus() {
  return request.get('/ai/status', { ...AI_REQUEST })
}
