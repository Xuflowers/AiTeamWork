/**
 * M3 闯关模式 —— 接口封装（SPEC §4.2 接口 #9–12）
 *
 * 负责人：willow-yo
 * 后端对应：backend/challenge/views.py
 */
import request from '@/api/request'

/** #9 动态关卡列表 */
export function fetchLevels() {
  return request.get('/levels')
}

/** #10 获取第 N 关的 5 道随机题 */
export function fetchLevel(levelIndex) {
  return request.get(`/challenge/${levelIndex}`)
}

/** #11 提交作答，返回得分与逐题解析 */
export function submitLevel(levelIndex, answers) {
  return request.post(`/challenge/${levelIndex}/submit`, { answers })
}

/** #12 我的闯关成绩（记录数组 + 汇总） */
export function fetchRecords() {
  return request.get('/challenge/records')
}
