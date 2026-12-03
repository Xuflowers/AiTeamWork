/**
 * 诗词库（M2）接口封装 —— SPEC §4.2 接口 #4–7 + G12
 *
 * 负责人：yefan123123 — feature/poem-crud 分支
 * 统一走 request.js 的 axios 实例：baseURL '/api/v1'，
 * 响应拦截器已把 {code, message, data} 解包成 data 直接返回。
 */
import request from './request'

/**
 * #4 诗词列表 / 筛选
 * @param {Object} params
 * @param {number} [params.page=1]        页码
 * @param {number} [params.size=10]       每页条数（最大 100）
 * @param {string} [params.dynasty]       朝代，精确匹配，如「唐」
 * @param {string|number} [params.poet]   诗人：id 精确匹配，姓名模糊匹配
 * @param {string} [params.tag]           标签，数组包含即命中
 * @param {string} [params.keyword]       标题或正文模糊搜索
 * @returns {Promise<{list: Array, total: number, page: number, size: number}>}
 */
export function fetchPoemList(params = {}) {
  return request.get('/poems', { params })
}

/**
 * 单条诗词详情（编辑回填 / 前台阅读）
 * @param {number} id
 */
export function fetchPoemDetail(id) {
  return request.get(`/poems/${id}`)
}

/**
 * #5 新增诗词（管理员）
 * @param {Object} data { title, content, poet, dynasty, translation, appreciation, tags }
 */
export function createPoem(data) {
  return request.post('/poems', data)
}

/**
 * #6 修改诗词（管理员）
 * @param {number} id
 * @param {Object} data 传全量字段用 PUT 语义
 */
export function updatePoem(id, data) {
  return request.put(`/poems/${id}`, data)
}

/**
 * #7 删除诗词（管理员）
 * 返回 { id, title, deleted_review_items }，deleted_review_items 用于二次确认时提示
 * 会一并清理多少条关联复习记录（需求文档 F4）。
 * @param {number} id
 */
export function deletePoem(id) {
  return request.delete(`/poems/${id}`)
}

/**
 * G12 批量导入（管理员）
 * @param {File} file .json 或 .csv 文件
 */
export function importPoemsByFile(file) {
  const form = new FormData()
  form.append('file', file)
  return request.post('/poems/import', form, {
    headers: { 'Content-Type': 'multipart/form-data' },
  })
}

/**
 * G12 批量导入（管理员，JSON 数组直接提交）
 * @param {Array<Object>} items
 */
export function importPoemsByJson(items) {
  return request.post('/poems/import', { items })
}

/**
 * 诗人下拉选项（复用 M6 已实现的 GET /api/v1/poets）
 * 注意：poets 接口是 DRF 分页格式 {count, next, previous, results}，
 * request.js 的拦截器对不含数字 code 的响应原样返回 res.data，所以这里要取 results。
 */
export function fetchPoetOptions(params = { size: 200 }) {
  return request.get('/poets', { params }).then((res) => {
    if (Array.isArray(res)) return res
    return res?.results || []
  })
}

/** 朝代枚举 —— 与后端 poets.models.Poet.Dynasties 保持一致 */
export const DYNASTY_OPTIONS = [
  '先秦', '秦', '汉', '魏晋十六国', '南北朝', '隋', '唐',
  '五代', '宋', '元', '明', '清', '近现代', '其他',
]
