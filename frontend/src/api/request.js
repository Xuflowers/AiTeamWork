/**
 * axios 封装（统一拦截）
 * - request 拦截：自动加 Authorization: Bearer <token>
 * - response 拦截：解包 { code, message, data }；401 清 token 跳登录；非 0 code 弹错误
 *
 * v1.5 新增：业务码 50301（AI 服务不可用）单独分支处理，见 CODE_AI_UNAVAILABLE 注释。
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
 */
const CODE_AI_UNAVAILABLE = 50301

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
      ElMessage.error('AI 助手暂不可用')
    } else if (err.response?.status === 401) {
      const userStore = useUserStore()
      userStore.logout()
      ElMessage.error('登录已过期，请重新登录')
      router.push({ path: '/auth/login', query: { redirect: router.currentRoute.value.fullPath } })
    } else if (err.response?.status === 403) {
      ElMessage.error('无权限访问')
    } else {
      ElMessage.error(err.message || '网络错误')
    }
    return Promise.reject(err)
  }
)

export default service
