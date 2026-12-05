/**
 * M2 诗词库 —— 筛选状态与地址栏同步
 *
 * 作用（B6）：把「关键词 / 朝代 / 诗人 / 标签 / 页码 / 每页条数」写进 URL 查询串，
 * 刷新页面、从详情返回、或在浏览器里后退一步，都能回到同一批筛选结果，
 * 也方便把某个筛选视图的链接直接发给别人。
 *
 * 实现上不依赖 vue-router：直接读写 window.location + history.replaceState，
 * 这样在静态预览页（没有 router 的环境）里也能工作，且不会污染路由实例。
 */

/** 语义筛选字段（不含分页） */
export const FILTER_KEYS = ['keyword', 'dynasty', 'poet', 'tag']
/** 与 el-pagination 的默认每页条数保持一致 */
export const DEFAULT_SIZE = 10
/** 后端 PoemPagination.max_page_size */
const MAX_SIZE = 100

/**
 * 把 URL 查询串解析成筛选对象；非法或缺省值一律回落到默认值。
 * @param {string} search 形如 '?keyword=月&page=2'
 * @returns {{keyword: string, dynasty: string, poet: string, tag: string, page: number, size: number}}
 */
export function readFiltersFromUrl(search) {
  const source = typeof search === 'string' ? search : ''
  const params = new URLSearchParams(source)
  const pick = (key) => (params.get(key) || '').trim()

  const rawPage = Number.parseInt(params.get('page') || '1', 10)
  const rawSize = Number.parseInt(params.get('size') || String(DEFAULT_SIZE), 10)

  return {
    keyword: pick('keyword'),
    dynasty: pick('dynasty'),
    poet: pick('poet'),
    tag: pick('tag'),
    page: Number.isFinite(rawPage) && rawPage > 0 ? rawPage : 1,
    size: Number.isFinite(rawSize) && rawSize > 0 ? Math.min(rawSize, MAX_SIZE) : DEFAULT_SIZE,
  }
}

/**
 * 把筛选对象写回地址栏。默认用 replaceState，避免每敲一个筛选条件就多出一条历史记录。
 * @param {{keyword: string, dynasty: string, poet: string, tag: string, page: number, size: number}} filters
 */
export function writeFiltersToUrl(filters) {
  if (typeof window === 'undefined' || !window.history || !window.history.replaceState) return

  const params = new URLSearchParams()
  FILTER_KEYS.forEach((key) => {
    const value = (filters[key] || '').trim()
    if (value) params.set(key, value)
  })
  if (filters.page > 1) params.set('page', String(filters.page))
  if (filters.size !== DEFAULT_SIZE) params.set('size', String(filters.size))

  const query = params.toString()
  const url = window.location.pathname + (query ? '?' + query : '') + window.location.hash
  window.history.replaceState(window.history.state, '', url)
}

/**
 * 当前地址栏里的筛选条件（便于在 popstate 事件里重新读取）。
 */
export function currentFiltersFromUrl() {
  if (typeof window === 'undefined') {
    return { keyword: '', dynasty: '', poet: '', tag: '', page: 1, size: DEFAULT_SIZE }
  }
  return readFiltersFromUrl(window.location.search)
}
