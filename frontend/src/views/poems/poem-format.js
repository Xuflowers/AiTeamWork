/**
 * M2 诗词库 —— 列表/详情共用的格式化工具
 *
 * 单独成文件的原因：卡片（PoemCard）与详情弹窗（PoemDetailDialog）都要显示时间，
 * 原来只写在 PoemList.vue 里，拆分后必须共用一份，避免两处格式化规则漂移。
 */

/**
 * 时间显示：后端给 ISO 串（如 2026-11-18T10:24:00+08:00），统一显示到分钟。
 *
 * 非法值（空、'null'、后端字段缺失、脏数据）一律显示 '-'。
 * 修复前直接 new Date(非法值).getFullYear() 会算出 NaN，页面出现「NaN-NaN-NaN NaN:NaN」。
 *
 * @param {string|number|Date|null|undefined} value
 * @returns {string}
 */
export function formatDateTime(value) {
  if (!value) return '-'
  const date = value instanceof Date ? value : new Date(value)
  if (Number.isNaN(date.getTime())) return '-'
  const pad = (n) => String(n).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} ` +
    `${pad(date.getHours())}:${pad(date.getMinutes())}`
}

/**
 * 卡片 / 详情标题行下方的「诗人 · 朝代 · 时间」元信息片段
 * @param {{poet_name?: string, dynasty?: string, updated_at?: string}} row
 * @returns {string[]}
 */
export function metaParts(row = {}) {
  const parts = [row.poet_name || '佚名']
  if (row.dynasty) parts.push(row.dynasty)
  const time = formatDateTime(row.updated_at)
  if (time !== '-') parts.push(time)
  return parts
}
