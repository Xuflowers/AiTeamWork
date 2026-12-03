/**
 * 用户态（Pinia）
 * - 负责登录后全局 token + role + user_id 存储
 * - 持久化到 localStorage，刷新页面保持登录
 *
 * M1 负责人 shangfendaji 实现真实 login / register 方法（调用 /api/v1/auth/*）
 */
import { defineStore } from 'pinia'

const TOKEN_KEY = 'poetry-platform-token'
const USER_KEY = 'poetry-platform-user'

export const useUserStore = defineStore('user', {
  state: () => {
    const savedUser = JSON.parse(localStorage.getItem(USER_KEY) || 'null')
    return {
      token: localStorage.getItem(TOKEN_KEY) || '',
      user: savedUser || { username: '', role: 'USER', id: null },
    }
  },
  getters: {
    isLoggedIn: (state) => !!state.token,
  },
  actions: {
    setLogin(token, user) {
      this.token = token
      this.user = user
      localStorage.setItem(TOKEN_KEY, token)
      localStorage.setItem(USER_KEY, JSON.stringify(user))
    },
    logout() {
      this.token = ''
      this.user = { username: '', role: 'USER', id: null }
      localStorage.removeItem(TOKEN_KEY)
      localStorage.removeItem(USER_KEY)
      // M1 接口实现后调 POST /api/v1/auth/logout
    },
  },
})
