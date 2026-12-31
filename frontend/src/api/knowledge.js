/**
 * v1.6 知识库资料管理接口（仅管理员）
 * 后端统一返回 { code, message, data }，request.js 已解包返回 data。
 */
import request from './request'

/** 资料列表 → { items, count, health } */
export function listDocuments() {
  return request.get('/knowledge/documents')
}

/**
 * 上传资料（multipart：file + kind + 可选 title）。
 * kind = 'DOC' 学习资料（需再调 ingestDocument 入库）；
 * kind = 'POEM' 诗词数据（需再调 importPoemRows 导入诗词库）。
 */
export function uploadDocument(formData) {
  return request.post('/knowledge/documents', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
    timeout: 60000,
  })
}

/** 预览抽取出的正文前 3000 字 */
export function previewDocument(id) {
  return request.get(`/knowledge/documents/${id}/preview`)
}

/** 入库 / 重新入库（先删旧块再写新块），切块 + 向量化耗时较长，超时放宽 */
export function ingestDocument(id) {
  return request.post(`/knowledge/documents/${id}/ingest`, {}, { timeout: 180000 })
}

/** 删除资料（含向量与原始文件） */
export function deleteDocument(id) {
  return request.delete(`/knowledge/documents/${id}`)
}

/** 诗词数据：解析预览（不写库），返回待导入清单与校验结果 */
export function previewPoemRows(id) {
  return request.get(`/knowledge/documents/${id}/poem-preview`)
}

/** 诗词数据：导入诗词库，导入后出现在「诗词库管理」页 */
export function importPoemRows(id) {
  return request.post(`/knowledge/documents/${id}/poem-import`, {}, { timeout: 120000 })
}
