/**
 * axios 封装（统一拦截）
 * - request 拦截：自动加 Authorization: Bearer <token>
 * - response 拦截：解包 { code, message, data }；401 清 token 跳登录；非 0 code 弹错误
 *
 * v1.5 新增：业务码 50301（AI 服务不可用）单独分支处理，见 CODE_AI_UNAVAILABLE 注释。
 * v1.5 补充：AI 请求在拿到 HTTP 响应之前就失败（断网 / 连接被拒 / 前端超时）时，
 *            同样提示「AI 助手暂不可用」，见 isAiRequest 注释。
 */
import axios from 'axios'
import { ElMessage } from 'element-plus'
import router from '@/router'
import { useUserStore } from '@/stores/user'

/**
 * 业务码：AI 服务不可用（SPEC §4.3）。
 *
 * 后端在 AI_API_KEY 缺失 / 上游超时 / 上游报错时返回本码，HTTP 状态同时为 503。
 *
 * 判断依据用**业务码**而非 HTTP 状态：业务码是 SPEC §4.3 定义的口径，
 * HTTP 状态只是当前恰好一一对应，未来若加网关层可能变化。
 * 因此两条拦截器都认这个业务码：错误拦截器接 HTTP 5xx 形态，
 * 成功拦截器接「网关把状态改成 2xx 但业务码不变」的形态。
 */
const CODE_AI_UNAVAILABLE = 50301

/** AI 不可用的统一提示文案（SPEC #51 L28：Key 缺失与断网都显示这一句）。 */
const MSG_AI_UNAVAILABLE = 'AI 助手暂不可用'

/**
 * 判断一个请求是否属于 AI 接口。
 *
 * 用途仅限「请求拿不到 HTTP 响应」的场景（断网、连接被拒、前端超时）——
 * 此时没有业务码可用，才需要另找依据判断该不该说 AI 的话。
 * 业务码仍是 AI 不可用的首要识别依据，本函数不参与业务码判定。
 *
 * 判定顺序（v1.5 code review F7 起）：
 *
 * 1. **显式标记优先**：`config.aiRequest === true`。`src/api/ai.js` 的四个方法
 *    全部自带这个标记，此处完全不解析路径。这样与后端路由形态彻底解耦 ——
 *    将来后端哪怕把落点改成 `/api/v1/explain`（无 `ai/` 段）、或前端为迁就先改
 *    路径，标记都不会静默失效。
 * 2. **路径兜底次之**：仅在没有显式标记时才按路径认，且要求 `ai/` 是**路径开头**
 *    的那一段（`^\/?ai\/`），不再接受中间段落。
 *    存在的唯一原因是 `ReviewPlay.vue` / `ChallengePlay.vue` 的 AI 讲解按钮直接
 *    `request.post('/explain', ...)`，没走 `ai.js`、不会打标记；
 *    这些按钮是 v1.5 T2.5 / T2.6 已由 develop 合入。
 *
 * 锚定到路径开头是刻意收紧的：`/mail/ai/x` 这类「非 AI 但中间含 ai 段」的路径
 * 不会再被误判（初版的正则 `/(^|\/)ai\//` 会命中它）。本项目的 `config.url`
 * 一律是相对 baseURL 的路径（`/chat` 等），不会带 `/api/v1` 前缀，
 * 所以锚定到开头不会漏判任何真实 AI 请求。
 */
function isAiRequest(config) {
  if (config?.aiRequest === true) return true
  const path = String(config?.url || '').split(/[?#]/)[0]
  return /^\/?ai\//.test(path)
}

const service = axios.create({
  baseURL: '/api/v1',  // vite proxy 会把 /api 转发到 Django
  timeout: 10000,
})

service.interceptors.request.use((config) => {
  const userStore = useUserStore()
  if (userStore.token) {
    config.headers.Authorization = `Bearer ${userStore.token}`
  }
  return config
})

service.interceptors.response.use(
  (res) => {
    // 后端统一返回 { code: 0, message: 'ok', data: ... }
    const body = res.data
    if (body && typeof body.code === 'number') {
      if (body.code === 0) return body.data  // 业务成功，直接返回 data
      // AI 不可用：业务码优先。当前后端给 50301 配的是 HTTP 503（走下面的错误拦截器），
      // 这里兜的是「网关把状态码改成 2xx、业务码不变」的情形，文案与清登录态口径保持一致。
      if (body.code === CODE_AI_UNAVAILABLE) {
        ElMessage.error(MSG_AI_UNAVAILABLE)
        return Promise.reject(body)
      }
      // 业务错误（非 0 code）
      ElMessage.error(body.message || '请求失败')
      return Promise.reject(body)
    }
    // 非统一响应（例如 Django debug 页面），直接返回
    return res.data
  },
  (err) => {
    // AI 服务不可用：提示人话，但**不清登录态、不跳登录页**。
    // AI 挂掉不代表用户登录失效，不能因为一个附加功能故障把人踢出去。
    // 放在最前判断：50301 响应不带 401，与 401 分支互斥，顺序只是防御性写法。
    if (err.response?.data?.code === CODE_AI_UNAVAILABLE) {
      ElMessage.error(MSG_AI_UNAVAILABLE)
    } else if (err.response?.status === 401) {
      const userStore = useUserStore()
      userStore.logout()
      ElMessage.error('登录已过期，请重新登录')
      router.push({ path: '/auth/login', query: { redirect: router.currentRoute.value.fullPath } })
    } else if (err.response?.status === 403) {
      ElMessage.error('无权限访问')
    } else if (!err.response && isAiRequest(err.config)) {
      // 断网 / 连接被拒 / 前端超时：AI 请求根本没拿到 HTTP 响应，也就没有业务码可用。
      // 规格要求断网时同样显示「AI 助手暂不可用」，所以这里按请求标记（优先）
      // 或请求路径（兜底）判断，详见 isAiRequest 注释。
      // `!err.response` 是关键约束：其它接口的网络错误仍走下面的通用分支，不误伤。
      ElMessage.error(MSG_AI_UNAVAILABLE)
    } else {
      ElMessage.error(err.message || '网络错误')
    }
    return Promise.reject(err)
  }
)

export default service
