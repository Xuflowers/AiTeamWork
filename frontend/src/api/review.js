/**
 * M4 复习模块 —— 接口封装（SPEC §4.2 接口 #13–#16）
 *
 * 负责人：Xuflowers
 * 后端对应：backend/review/views.py
 */
import request from '@/api/request'

/** #13 复习计划列表（支持 ?only_due=true ?sort=mastery_asc/next_review/wrong_count） */
export function fetchReviewList(params) {
  return request.get('/review/', { params })
}

/** #15 批量 / 单首初始化复习项（poem_ids=[id] 即为诗词库单首加入复习） */
export function reviewInit(poemIds) {
  return request.post('/review/init/', { poem_ids: poemIds })
}

/** #14 上报答题结果 → 触发 mastery 算法 */
export function recordResult({ poemId, isCorrect }) {
  return request.post('/review/record/', { poem_id: poemId, is_correct: isCorrect })
}

/** #16 复习统计（due / mastery_avg / 分段分布） */
export function fetchReviewStats() {
  return request.get('/review/stats/')
}
