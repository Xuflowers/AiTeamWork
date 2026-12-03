/**
 * axios 封装（统一拦截）
 * - request 拦截：自动加 Authorization: Bearer <token>
 * - response 拦截：解包 { code, message, data }；401 清 token 跳登录；非 0 code 弹错误
 */
import axios from 'axios'
import { ElMessage } from 'element-plus'
import router from '@/router'
import { useUserStore } from '@/stores/user'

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
    if (err.response?.status === 401) {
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
