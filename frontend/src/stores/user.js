/**
 * 用户态（Pinia）
 * - 登录/注册/登出动作，持久化到 localStorage
 * - 刷新页面保持登录；令牌失效自动清理
 */
import { defineStore } from 'pinia'
import { login as apiLogin, logout as apiLogout, register as apiRegister } from '@/api/auth'

const TOKEN_KEY = 'poetry-platform-token'
const USER_KEY = 'poetry-platform-user'

const EMPTY_USER = { username: '', role: 'USER', id: null, status: 'ACTIVE' }

export const useUserStore = defineStore('user', {
  state: () => {
    let savedUser = null
    try {
      savedUser = JSON.parse(localStorage.getItem(USER_KEY) || 'null')
    } catch {
      savedUser = null
    }
    return {
      token: localStorage.getItem(TOKEN_KEY) || '',
      user: savedUser || { ...EMPTY_USER },
    }
  },
  getters: {
    isLoggedIn: (state) => !!state.token,
    isAdmin: (state) => state.user?.role === 'ADMIN',
  },
  actions: {
    setLogin(token, user) {
      this.token = token
      this.user = user
      localStorage.setItem(TOKEN_KEY, token)
      localStorage.setItem(USER_KEY, JSON.stringify(user))
    },
    async login(credentials) {
      const data = await apiLogin(credentials)
      this.setLogin(data.token, data.user)
      return data
    },
    async register(payload) {
      return apiRegister(payload)
    },
    async logout() {
      try {
        if (this.token) await apiLogout()
      } catch {
        // 令牌已失效也照常清理本地状态
      }
      this.token = ''
      this.user = { ...EMPTY_USER }
      localStorage.removeItem(TOKEN_KEY)
      localStorage.removeItem(USER_KEY)
    },
  },
})
