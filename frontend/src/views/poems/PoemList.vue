<template>
  <div class="page poem-library">
    <div class="page-head">
      <h2 class="page-title">{{ pageTitle }}</h2>
      <div v-if="isAdmin" class="head-actions">
        <el-button type="primary" @click="openCreate">+ 新增诗词</el-button>
        <el-button plain @click="importVisible = true">批量导入</el-button>
      </div>
    </div>

    <div class="library-body">
      <PoemFilterPanel
        :filters="filters"
        :poets="poets"
        :tag-options="tagOptions"
        :total="total"
        :active-count="activeConditionCount"
        @filter="setFilter"
        @query="reload"
        @reset="resetFilters"
      />

      <section class="poem-list-wrap">
        <!-- 错误态（A1）：接口失败时给出可重试的界面，而不是停在旧数据上装没事 -->
        <el-result
          v-if="error"
          icon="error"
          title="诗词列表加载失败"
          :sub-title="error"
          class="list-feedback"
        >
          <template #extra>
            <el-button type="primary" plain @click="loadList">重新加载</el-button>
          </template>
        </el-result>

        <!-- 空态（B4）：区分「库里还没有诗」与「筛选后没有结果」 -->
        <template v-else-if="!loading && items.length === 0">
          <el-empty v-if="hasActiveFilter" description="没有符合条件的诗词">
            <el-button plain @click="resetFilters">清空筛选条件</el-button>
          </el-empty>
          <el-empty v-else :description="isAdmin ? '诗词库还是空的' : '诗词库暂无内容'">
            <template v-if="isAdmin">
              <el-button type="primary" @click="openCreate">新增第一首</el-button>
              <el-button plain @click="importVisible = true">批量导入</el-button>
            </template>
          </el-empty>
        </template>

        <template v-else>
          <div v-loading="loading" class="list-body">
            <PoemCard
              v-for="row in items"
              :key="row.id"
              :row="row"
              :is-admin="isAdmin"
              :is-logged-in="isLoggedIn"
              @open="openDetail"
              @edit="openEdit"
              @remove="confirmDelete"
              @add-to-review="addToReview"
            />
          </div>

          <el-pagination
            v-if="total > 0"
            v-model:current-page="filters.page"
            v-model:page-size="filters.size"
            class="list-pagination"
            :total="total"
            :page-sizes="[10, 20, 50]"
            layout="total, sizes, prev, pager, next"
            @current-change="loadList"
            @size-change="reload"
          />
        </template>
      </section>
    </div>

    <PoemFormDialog
      v-model="formVisible"
      :mode="formMode"
      :initial="formInitial"
      :poets="poets"
      :tag-options="tagOptions"
      @saved="afterSaved"
    />

    <PoemDetailDialog
      v-model="detailVisible"
      :poem="detail"
      :loading="detailLoading"
      :index="detailIndex"
      :total="total"
      :has-prev="canPrev"
      :has-next="canNext"
      @prev="goPrev"
      @next="goNext"
    />

    <PoemImportDialog
      v-model="importVisible"
      :importing="importing"
      @update:importing="importing = $event"
      @imported="afterImported"
    />
  </div>
</template>

<script setup>
/**
 * M2 诗词库管理 —— 页面容器
 * 负责人：yefan123123
 *
 * 本文件只做编排：取数、筛选状态、URL 同步、跨页游走。
 * 视图拆给了下面四个组件（B12），样式规约见 docs/渲染风格规约.md §6.3 与 §5.6。
 *
 * 接口：#4 列表 / #5 新增 / #6 更新 / #7 删除 / #22 详情 / #23 批量导入
 */
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { useUserStore } from '@/stores/user'
import {
  fetchPoemList,
  fetchPoemDetail,
  deletePoem,
  fetchPoetOptions,
} from '@/api/poems'
import { reviewInit } from '@/api/review'
import { DEFAULT_SIZE, readFiltersFromUrl, writeFiltersToUrl } from './poem-url-sync'
import PoemFilterPanel from './components/PoemFilterPanel.vue'
import PoemCard from './components/PoemCard.vue'
import PoemFormDialog from './components/PoemFormDialog.vue'
import PoemDetailDialog from './components/PoemDetailDialog.vue'
import PoemImportDialog from './components/PoemImportDialog.vue'

const userStore = useUserStore()
const isAdmin = computed(() => userStore.user?.role === 'ADMIN')
/** 是否已登录（有 token） —— 用于控制「加入复习」按钮显隐 */
const isLoggedIn = computed(() => !!userStore.token)
const pageTitle = computed(() => (isAdmin.value ? '诗词库管理' : '诗词库'))

/* ---------- 列表状态 ---------- */
const filters = reactive({
  keyword: '',
  dynasty: '',
  poet: '',
  tag: '',
  page: 1,
  size: DEFAULT_SIZE,
})

const items = ref([])
const total = ref(0)
const loading = ref(false)
/** 加载失败的说明，非空即渲染错误态 */
const error = ref('')

const poets = ref([])

/** 标签选项：内置常用标签 + 当前结果里出现过的标签，避免手打出的脏数据继续扩散 */
const BASE_TAGS = ['思乡', '送别', '咏月', '边塞', '田园', '豪放', '婉约', '五言绝句', '七言律诗', '宋词']
const tagOptions = computed(() => {
  const seen = new Set(BASE_TAGS)
  items.value.forEach((row) => {
    ;(row.tags || []).forEach((tag) => seen.add(tag))
  })
  return [...seen]
})

const activeConditionCount = computed(
  () => ['keyword', 'dynasty', 'poet', 'tag'].filter((key) => String(filters[key] || '').trim()).length,
)
const hasActiveFilter = computed(() => activeConditionCount.value > 0)

/**
 * 把 axios / 后端错误转成一句中文。
 * request.js 的拦截器已经把统一错误体的 message 弹成 toast 了，但它 reject 的是
 * 原始 axios error，err.message 是「Request failed with status code 404」这类英文，
 * 直接塞进 el-result 的 sub-title 会很突兀。
 *
 * ⚠️ 关键区分（issue #84）：走到这里的不一定是 axios 错误。
 * 渲染期抛出的 TypeError、取值越界、undefined 调属性等**代码异常**也会被
 * 外层的 try/catch 捞到。旧实现在 `!status` 时一律说「无法连接后端服务」，
 * 结果把代码 bug 误报成网络故障 —— 让排查方向整个跑偏。
 *
 * 现在用 `isAxiosError` 区分：
 *   - 是 axios 错误且没有 response → 真的是网络层问题（断网 / 后端没起 / 跨域被拦）
 *   - 不是 axios 错误           → 代码异常，明说「页面出错」并把原始信息带上
 */
function describeError(err) {
  // request.js 两条 reject 路径（v1.5 改动确认）：
  //   路径 A（HTTP 4xx/5xx 或无网络）→ reject(err)       — axios error，有 .response
  //   路径 B（HTTP 200 但业务码非 0）→ reject(body)       — 只有 {code, message}，无 .response
  // describeError 必须同时覆盖两者，否则路径 B 会误报「无法连接后端」
  if (err && typeof err === 'object' && !err.response && 'code' in err) {
    const m = String(err.message || '')
    if (/[\u4e00-\u9fa5]/.test(m)) return m
    return `请求失败 (code=${err.code})`
  }
  const status = err?.response?.status
  const code = err?.response?.data?.code
  const serverMessage = err?.response?.data?.message
  if (serverMessage && /[\u4e00-\u9fa5]/.test(serverMessage)) return serverMessage
  if (code === 40401) return '这部分内容已经不在了，请刷新后重试'
  if (status === 401) return '登录状态已失效，请重新登录'
  if (status === 403) return '当前账号没有查看诗词库的权限'
  if (status === 404) return '请求的接口不存在，请确认后端已启动并是最新版本'
  if (status >= 500) return '后端服务异常，请稍后重试'
  if (err?.code === 'ECONNABORTED') return '请求超时，请检查后端是否已启动'

  // 没有 HTTP 响应：要分清是「网络真的不通」还是「代码自己抛的异常」
  if (!status) {
    if (!err?.isAxiosError) {
      // 非 axios 错误 —— 这是前端代码问题，不是后端问题。
      // 把原始信息原样带出来，方便直接定位；不要再说「连不上后端」误导排查。
      const raw = err?.message || String(err)
      return `页面渲染出错：${raw}（请把这条信息发给开发者，不是后端故障）`
    }
    return '无法连接后端服务，请确认后端已启动（默认 8000 端口）'
  }
  return err?.message || '加载失败，请稍后重试'
}

/* ---------- 取数 ---------- */
function buildParams() {
  const params = { page: filters.page, size: filters.size }
  const keyword = filters.keyword.trim()
  if (keyword) params.keyword = keyword
  if (filters.dynasty) params.dynasty = filters.dynasty
  if (filters.poet) params.poet = filters.poet
  if (filters.tag) params.tag = filters.tag
  return params
}

async function loadList() {
  loading.value = true
  error.value = ''
  try {
    const data = await fetchPoemList(buildParams())
    items.value = data.list || []
    total.value = data.total || 0

    // 删到当前页空了但总数还在：自动退一页重取
    if (items.value.length === 0 && total.value > 0 && filters.page > 1) {
      filters.page -= 1
      await loadList()
      return
    }
    syncUrl()
  } catch (err) {
    // 诊断 log：把完整 err 对象打印出来，F12 → Console 看就能知道 axios 到底 reject 了什么
    // 正常情况下 poet=17 后端返回 HTTP 200 code=0 不应该进 catch — 进了就说明有问题
    console.warn('[PoemList loadList FAILED]', {
      err,
      'err.response': err?.response,
      'err.response.status': err?.response?.status,
      'err.response.data': err?.response?.data,
      'err.code': err?.code,
      'err.message': err?.message,
      hasCodeOnly: !err?.response && typeof err === 'object' && 'code' in err,
    })
    error.value = describeError(err)
    items.value = []
    total.value = 0
  } finally {
    loading.value = false
  }
}

function syncUrl() {
  writeFiltersToUrl(filters)
}

function setFilter({ key, value }) {
  if (!(key in filters)) return
  filters[key] = value
  filters.page = 1
  loadList()
}

function reload() {
  filters.page = 1
  loadList()
}

function resetFilters() {
  filters.keyword = ''
  filters.dynasty = ''
  filters.poet = ''
  filters.tag = ''
  filters.page = 1
  loadList()
}

async function loadPoets() {
  try {
    poets.value = await fetchPoetOptions()
  } catch {
    poets.value = []
  }
}

/* ---------- 详情（B7：上一首 / 下一首） ---------- */
const detailVisible = ref(false)
const detailLoading = ref(false)
const detail = ref(null)

const detailIndex = computed(() => {
  if (!detail.value?.id) return 0
  const idx = items.value.findIndex((row) => row.id === detail.value.id)
  return idx < 0 ? 0 : idx + 1
})
const canPrev = computed(() => detailIndex.value > 1 || filters.page > 1)
const canNext = computed(() => {
  const totalPages = Math.ceil(total.value / filters.size)
  return detailIndex.value > 0 && (detailIndex.value < items.value.length || filters.page < totalPages)
})

async function openDetail(row) {
  detailVisible.value = true
  detail.value = row
  detailLoading.value = true
  try {
    const full = await fetchPoemDetail(row.id)
    detail.value = full
  } catch {
    // 详情接口失败时先展示列表里的摘要字段，正文区会显示原文提示
  } finally {
    detailLoading.value = false
  }
}

async function goPrev() {
  const idx = detailIndex.value - 1
  if (idx > 0) {
    openDetail(items.value[idx - 1])
    return
  }
  if (filters.page > 1) {
    filters.page -= 1
    await loadList()
    if (items.value.length) openDetail(items.value[items.value.length - 1])
  }
}

async function goNext() {
  const idx = detailIndex.value - 1
  if (idx >= 0 && idx < items.value.length - 1) {
    openDetail(items.value[idx + 1])
    return
  }
  const totalPages = Math.ceil(total.value / filters.size)
  if (filters.page < totalPages) {
    filters.page += 1
    await loadList()
    if (items.value.length) openDetail(items.value[0])
  }
}

/* ---------- 新增 / 编辑 ---------- */
const formVisible = ref(false)
const formMode = ref('create')
const formInitial = ref(null)

function openCreate() {
  formMode.value = 'create'
  formInitial.value = null
  formVisible.value = true
}

/**
 * 编辑（A2）：先把完整正文取到再开表单。
 * 取不到就不开，避免用户在空正文上点保存把原文覆盖掉。
 */
async function openEdit(row) {
  try {
    const full = await fetchPoemDetail(row.id)
    formMode.value = 'edit'
    formInitial.value = full
    formVisible.value = true
  } catch (err) {
    ElMessage.error(err?.message || '无法加载这首诗词的完整内容，请稍后重试')
  }
}

function afterSaved() {
  loadList()
  loadPoets()
}

/* ---------- 删除（A3） ---------- */
async function confirmDelete(row) {
  try {
    await ElMessageBox.confirm(
      `确定删除《${row.title}》吗？删除后不可恢复；已生成的复习记录会一并清理。闯关关卡按诗词数量生成，删除后关卡数可能变少。`,
      '删除确认',
      { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消' },
    )
  } catch {
    return // 用户取消
  }

  try {
    const result = await deletePoem(row.id)
    const count = result?.deleted_review_items ?? 0
    ElMessage.success(count > 0 ? `已删除，同时清理 ${count} 条复习记录` : '已删除')

    // 删的是本页最后一条且不在第一页时退一页；失败也不影响后续刷新
    if (items.value.length === 1 && filters.page > 1) filters.page -= 1
    await loadList()
  } catch {
    // 失败提示由拦截器弹出；这里保持当前页，让用户能重试
  }
}

/* ---------- M2→M4 主动入口：加入复习计划（SPEC F9 / SPEC §4.2.x #15） ---------- */
/**
 * 诗词库单首加入复习：调 /api/v1/review/init/，poem_ids 传单元素数组。
 * 后端幂等，已存在的 poem 不会重复创建，skipped 数就是跳过的数量。
 */
async function addToReview(row) {
  try {
    const result = await reviewInit([row.id])
    const created = result?.created ?? 0
    const skipped = result?.skipped ?? 0
    if (created > 0) {
      ElMessage.success(`《${row.title}》已加入复习计划`)
    } else if (skipped > 0) {
      ElMessage.info(`《${row.title}》已在复习计划中，无需重复加入`)
    } else {
      ElMessage.info('已处理')
    }
  } catch {
    // 失败提示由 request.js 拦截器弹出
  }
}

/* ---------- 批量导入 ---------- */
const importVisible = ref(false)
const importing = ref(false)

/** 导入结果里的标题来自用户上传的文件，拼进 HTML 前必须转义 */
function escapeHtml(text) {
  const map = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }
  return String(text).replace(/[&<>"']/g, (ch) => map[ch])
}

function afterImported(result) {
  const created = result?.created ?? result?.success_count ?? 0
  const skipped = result?.skipped ?? result?.skipped_count ?? 0
  const failed = result?.failed ?? result?.failed_count ?? 0
  const sameTitle = result?.same_title ?? []
  const lines = [`成功导入 ${created} 首`]
  if (skipped) lines.push(`跳过重复 ${skipped} 首`)
  if (failed) lines.push(`失败 ${failed} 首`)

  // 同名不同正文不算重复（同一诗题下确有不同作品），但要提醒可能录重了
  let tip = ''
  if (sameTitle.length) {
    const names = sameTitle.slice(0, 5).map((t) => `《${escapeHtml(t)}》`).join('、')
    const more = sameTitle.length > 5 ? ` 等 ${sameTitle.length} 首` : ''
    tip = `这些标题库里已经存在：${names}${more}，请确认是否录重了。`
  }

  if (!tip) {
    ElMessageBox.alert(lines.join('，'), '导入完成', { confirmButtonText: '知道了' }).catch(() => {})
  } else {
    // 只有带提醒时才用 HTML，标题已转义
    ElMessageBox.alert(
      `<div>${escapeHtml(lines.join('，'))}。<p style="margin:8px 0 0;color:#b88230">${tip}</p></div>`,
      '导入完成',
      { confirmButtonText: '知道了', dangerouslyUseHTMLString: true },
    ).catch(() => {})
  }

  loadList()
  loadPoets()
}

/* ---------- 生命周期 ---------- */
function onPopState() {
  const next = readFiltersFromUrl(window.location.search)
  Object.assign(filters, next)
  loadList()
}

onMounted(() => {
  // B6：刷新 / 后退都能回到同一批筛选结果
  Object.assign(filters, readFiltersFromUrl(window.location.search))
  loadList()
  loadPoets()
  window.addEventListener('popstate', onPopState)
})

onBeforeUnmount(() => {
  window.removeEventListener('popstate', onPopState)
})
</script>

<style scoped lang="scss">
.page-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: $spacing-base;
  margin-bottom: $spacing-base;
}

.page-title {
  margin: 0;
  font-family: $font-song;
  font-size: 22px;
  font-weight: 700;
  color: var(--el-color-primary-dark-2);
  letter-spacing: 2px;
}

.head-actions {
  display: flex;
  gap: $spacing-sm;
}

.head-actions :deep(.el-button) {
  margin-left: 0;
}

.library-body {
  display: flex;
  align-items: flex-start;
  gap: $spacing-base;
}

.poem-list-wrap {
  flex: 1;
  min-width: 0;
}

.list-feedback {
  padding: $spacing-2xl 0;
}

.list-pagination {
  display: flex;
  justify-content: flex-end;
  margin-top: $spacing-lg;
}

/* B2：窄屏单列，筛选面板改为可折叠的整宽区块 */
@media (max-width: 900px) {
  .page {
    padding: $spacing-base $spacing-md;
  }

  .page-head {
    flex-wrap: wrap;
  }

  .page-title {
    font-size: 19px;
  }

  .library-body {
    flex-direction: column;
    gap: $spacing-md;
  }

  .poem-list-wrap {
    width: 100%;
  }

  .list-pagination {
    justify-content: center;
  }
}

@media (max-width: 600px) {
  .head-actions {
    width: 100%;
  }

  .head-actions :deep(.el-button) {
    flex: 1;
  }
}
</style>
