/**
 * M1 鉴权接口封装。
 * 后端统一返回 { code, message, data }，request.js 已解包返回 data。
 */
import request from './request'

/** #1 注册：{ username, password, confirm_password } */
export function register(data) {
  return request.post('/auth/register', data)
}

/** #2 登录：{ username, password } → { token, user } */
export function login(data) {
  return request.post('/auth/login', data)
}

/** #3 登出 */
export function logout() {
  return request.post('/auth/logout')
}
