/**
 * M5 管理员用户管理接口封装。
 * 后端统一返回 { code, message, data }，request.js 已解包返回 data。
 */
import request from './request'

/** #20 用户列表：{ page, size } → { list, total } */
export function getUsers(params) {
  return request.get('/admin/users', { params })
}

/** #21 禁用/启用：{ status: 'ACTIVE' | 'DISABLED' } → 更新后的用户 */
export function updateUserStatus(id, status) {
  return request.patch(`/admin/users/${id}/status`, { status })
}
