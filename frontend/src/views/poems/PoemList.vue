<!--
  M2 诗词库管理
  负责人：yefan123123
  规约：docs/渲染风格规约.md §6.3（左侧筛选 + 右侧卡片）+ §5.6 诗词卡片
  接口：SPEC §4.2 #4 列表 / #5 新增 / #6 修改 / #7 删除 / #22 详情 / #23 批量导入（G12）
-->
<template>
  <div class="page poem-library">
    <div class="page-head">
      <h2>📜 {{ isAdmin ? '诗词库管理' : '诗词库' }}</h2>
      <div class="head-actions">
        <el-button v-if="isAdmin" type="primary" @click="openCreate">+ 新增诗词</el-button>
        <el-button v-if="isAdmin" @click="importVisible = true">批量导入</el-button>
      </div>
    </div>

    <div class="library-body">
      <!-- 左栏：筛选（§6.3）-->
      <aside class="filter-panel">
        <el-card>
          <template #header>筛选</template>

          <div class="filter-field">
            <label class="filter-label">关键词</label>
            <el-input
              v-model="filters.keyword"
              placeholder="标题或正文"
              clearable
              @keyup.enter="reload"
              @clear="reload"
            />
          </div>

          <div class="filter-field">
            <label class="filter-label">朝代</label>
            <el-select v-model="filters.dynasty" placeholder="全部朝代" clearable @change="reload">
              <el-option v-for="d in DYNASTY_OPTIONS" :key="d" :label="d" :value="d" />
            </el-select>
          </div>

          <div class="filter-field">
            <label class="filter-label">诗人</label>
            <el-select v-model="filters.poet" placeholder="全部诗人" clearable filterable @change="reload">
              <el-option v-for="p in poets" :key="p.id" :label="p.name" :value="p.id" />
            </el-select>
          </div>

          <div class="filter-field">
            <label class="filter-label">标签</label>
            <el-select
              v-model="filters.tag"
              placeholder="如 思乡"
              clearable
              filterable
              allow-create
              default-first-option
              @change="reload"
            >
              <el-option v-for="t in tagOptions" :key="t" :label="t" :value="t" />
            </el-select>
          </div>

          <div class="filter-actions">
            <el-button type="primary" @click="reload">查询</el-button>
            <el-button @click="resetFilters">重置</el-button>
          </div>
        </el-card>

        <p class="filter-summary">
          共 <strong>{{ total }}</strong> 首
          <span v-if="activeConditionCount"> · {{ activeConditionCount }} 个筛选条件</span>
        </p>
      </aside>

      <!-- 右栏：卡片列表（§5.6）-->
      <section class="poem-list-wrap" v-loading="loading">
        <el-empty v-if="!loading && items.length === 0" description="没有符合条件的诗词" />

        <article v-for="row in items" :key="row.id" class="poem-card" @click="openDetail(row)">
          <header class="poem-head">
            <div class="poem-head-main">
              <h3 class="poem-title">{{ row.title }}</h3>
              <p class="poem-meta">
                {{ row.poet_name || '佚名' }}
                <span v-if="row.dynasty" class="meta-sep">·</span>
                <span v-if="row.dynasty">{{ row.dynasty }}</span>
                <span class="meta-sep">·</span>
                <span>{{ formatDateTime(row.updated_at) }}</span>
              </p>
            </div>
            <div v-if="isAdmin" class="poem-actions" @click.stop>
              <el-button size="small" @click="openEdit(row)">编辑</el-button>
              <el-button size="small" type="danger" @click="confirmDelete(row)">删除</el-button>
            </div>
          </header>

          <p v-if="row.content_preview" class="poem-content">{{ row.content_preview }}</p>

          <div v-if="row.tags && row.tags.length" class="poem-tags" @click.stop>
            <el-tag v-for="t in row.tags" :key="t" size="small">{{ t }}</el-tag>
          </div>
        </article>

        <el-pagination
          v-if="total > 0"
          v-model:current-page="filters.page"
          v-model:page-size="filters.size"
          :page-sizes="[10, 20, 50]"
          :total="total"
          layout="total, sizes, prev, pager, next"
          class="list-pagination"
          @current-change="loadList"
          @size-change="reload"
        />
      </section>
    </div>

    <!-- 新增 / 编辑弹窗：接口 #5 / #6 -->
    <el-dialog v-model="formVisible" :title="form.id ? '编辑诗词' : '新增诗词'" width="640px">
      <el-form :model="form" :rules="rules" ref="formRef" label-width="90px">
        <el-form-item label="标题" prop="title">
          <el-input v-model="form.title" placeholder="如：静夜思" />
        </el-form-item>
        <el-form-item label="诗人" prop="poet">
          <el-select v-model="form.poet" placeholder="选择诗人（可留空）" clearable filterable style="width: 100%">
            <el-option v-for="p in poets" :key="p.id" :label="`${p.name}（${p.dynasty}）`" :value="p.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="朝代">
          <el-select v-model="form.dynasty" placeholder="留空则从诗人档案继承" clearable style="width: 100%">
            <el-option v-for="d in DYNASTY_OPTIONS" :key="d" :label="d" :value="d" />
          </el-select>
        </el-form-item>
        <el-form-item label="正文" prop="content">
          <el-input v-model="form.content" type="textarea" :rows="5" placeholder="诗词正文，换行可直接回车" />
        </el-form-item>
        <el-form-item label="译文">
          <el-input v-model="form.translation" type="textarea" :rows="3" />
        </el-form-item>
        <el-form-item label="赏析">
          <el-input v-model="form.appreciation" type="textarea" :rows="3" />
        </el-form-item>
        <el-form-item label="标签">
          <el-select
            v-model="form.tags"
            multiple
            filterable
            allow-create
            default-first-option
            placeholder="回车创建标签，如 思乡 / 五言绝句"
            style="width: 100%"
          >
            <el-option v-for="t in tagOptions" :key="t" :label="t" :value="t" />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="formVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="submitForm">保存</el-button>
      </template>
    </el-dialog>

    <!-- 详情弹窗：接口 #22（普通用户也能看） -->
    <el-dialog v-model="detailVisible" :title="detail.title" width="620px">
      <p class="detail-meta">
        {{ detail.poet_name || '佚名' }}
        <el-tag v-if="detail.dynasty" size="small" style="margin-left: 6px">{{ detail.dynasty }}</el-tag>
      </p>
      <pre class="detail-content">{{ detail.content }}</pre>
      <template v-if="detail.translation">
        <h4>译文</h4>
        <p class="detail-text">{{ detail.translation }}</p>
      </template>
      <template v-if="detail.appreciation">
        <h4>赏析</h4>
        <p class="detail-text">{{ detail.appreciation }}</p>
      </template>
    </el-dialog>

    <!-- 批量导入弹窗：G12 / 接口 #23 -->
    <el-dialog v-model="importVisible" title="批量导入诗词" width="560px">
      <el-alert
        type="info"
        :closable="false"
        show-icon
        title="支持 .json 与 .csv；标题 + 正文完全相同的条目会被跳过"
        style="margin-bottom: 12px"
      />
      <p class="import-hint">CSV 表头：title,content,dynasty,poet_name,translation,appreciation,tags（tags 用竖线分隔）</p>
      <el-upload
        drag
        :auto-upload="false"
        :limit="1"
        accept=".json,.csv"
        :on-change="onFileChange"
        :on-remove="() => (importFile = null)"
      >
        <div class="upload-slot">把 .json 或 .csv 文件拖到这里，或点击选择</div>
      </el-upload>
      <template #footer>
        <el-button @click="importVisible = false">取消</el-button>
        <el-button type="primary" :loading="importing" :disabled="!importFile" @click="doImport">开始导入</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { useUserStore } from '@/stores/user'
import {
  fetchPoemList,
  fetchPoemDetail,
  createPoem,
  updatePoem,
  deletePoem,
  importPoemsByFile,
  fetchPoetOptions,
  DYNASTY_OPTIONS,
} from '@/api/poems'

const userStore = useUserStore()
const isAdmin = computed(() => userStore.user?.role === 'ADMIN')

const loading = ref(false)
const items = ref([])
const total = ref(0)
const poets = ref([])
const tagOptions = ref(['思乡', '送别', '咏月', '边塞', '田园', '豪放', '婉约', '五言绝句', '七言律诗', '宋词'])

const filters = reactive({ keyword: '', dynasty: '', poet: '', tag: '', page: 1, size: 10 })

const activeConditionCount = computed(
  () => [filters.keyword, filters.dynasty, filters.poet, filters.tag].filter(Boolean).length
)

function formatDateTime(value) {
  if (!value) return '-'
  const d = new Date(value)
  const pad = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`
}

async function loadList() {
  loading.value = true
  try {
    const params = { page: filters.page, size: filters.size }
    if (filters.keyword) params.keyword = filters.keyword
    if (filters.dynasty) params.dynasty = filters.dynasty
    if (filters.poet) params.poet = filters.poet
    if (filters.tag) params.tag = filters.tag
    const data = await fetchPoemList(params)
    items.value = data.list || []
    total.value = data.total || 0
  } finally {
    loading.value = false
  }
}

function reload() {
  filters.page = 1
  loadList()
}

function resetFilters() {
  Object.assign(filters, { keyword: '', dynasty: '', poet: '', tag: '', page: 1 })
  loadList()
}

async function loadPoets() {
  try {
    poets.value = await fetchPoetOptions()
  } catch (e) {
    poets.value = []
  }
}

// ---------- 新增 / 编辑 ----------
const formVisible = ref(false)
const saving = ref(false)
const formRef = ref(null)
const form = reactive({
  id: null, title: '', poet: null, dynasty: '', content: '',
  translation: '', appreciation: '', tags: [],
})
const rules = {
  title: [{ required: true, message: '请输入标题', trigger: 'blur' }],
  content: [{ required: true, message: '请输入诗词正文', trigger: 'blur' }],
}

function resetForm() {
  Object.assign(form, {
    id: null, title: '', poet: null, dynasty: '', content: '',
    translation: '', appreciation: '', tags: [],
  })
  formRef.value?.clearValidate()
}

function openCreate() {
  resetForm()
  formVisible.value = true
}

async function openEdit(row) {
  // 列表接口只带预览，编辑要整条记录，所以先查一次详情
  resetForm()
  Object.assign(form, {
    id: row.id,
    title: row.title,
    poet: row.poet,
    dynasty: row.dynasty || '',
    content: '',
    translation: '',
    appreciation: '',
    tags: [...(row.tags || [])],
  })
  try {
    const full = await fetchPoemDetail(row.id)
    Object.assign(form, {
      content: full.content || '',
      translation: full.translation || '',
      appreciation: full.appreciation || '',
    })
  } catch (e) {
    ElMessage.warning('已加载列表信息，正文请按需补齐')
  }
  formVisible.value = true
}

async function submitForm() {
  await formRef.value.validate()
  saving.value = true
  const payload = {
    title: form.title,
    content: form.content,
    poet: form.poet || null,
    dynasty: form.dynasty || '',
    translation: form.translation || '',
    appreciation: form.appreciation || '',
    tags: form.tags || [],
  }
  try {
    if (form.id) {
      await updatePoem(form.id, payload)
      ElMessage.success('修改成功')
    } else {
      await createPoem(payload)
      ElMessage.success('新增成功')
    }
    formVisible.value = false
    await Promise.all([loadList(), loadPoets()])
  } finally {
    saving.value = false
  }
}

// ---------- 详情 ----------
const detailVisible = ref(false)
const detail = ref({})

async function openDetail(row) {
  try {
    detail.value = await fetchPoemDetail(row.id)
  } catch (e) {
    detail.value = row
  }
  detailVisible.value = true
}

// ---------- 删除（需求 F4：二次确认 + 关联记录兜底）----------
async function confirmDelete(row) {
  try {
    await ElMessageBox.confirm(
      `确定删除《${row.title}》吗？删除后不可恢复，关联的闯关与复习记录会一并清理。`,
      '删除确认',
      { type: 'warning', confirmButtonText: '确定删除', cancelButtonText: '取消' }
    )
  } catch (e) {
    return // 用户取消
  }
  const result = await deletePoem(row.id)
  const removed = result?.deleted_review_items || 0
  ElMessage.success(
    removed ? `已删除《${row.title}》，同时移除 ${removed} 条复习记录` : `已删除《${row.title}》`
  )
  if (items.value.length === 1 && filters.page > 1) filters.page -= 1
  await loadList()
}

// ---------- 批量导入 G12 ----------
const importVisible = ref(false)
const importing = ref(false)
const importFile = ref(null)

function onFileChange(file) {
  importFile.value = file.raw
}

async function doImport() {
  importing.value = true
  try {
    const result = await importPoemsByFile(importFile.value)
    const msg = `导入完成：新增 ${result.created} 条，跳过重复 ${result.skipped} 条，失败 ${result.failed} 条`
    ElMessage.success(msg)
    if (result.errors?.length) {
      ElMessageBox.alert(
        result.errors.map((e) => `第 ${e.index} 条 ${e.title || ''}：${e.reason}`).join('\n'),
        '以下条目未能导入',
        { type: 'warning' }
      )
    }
    importVisible.value = false
    importFile.value = null
    reload()
    await loadPoets()
  } finally {
    importing.value = false
  }
}

onMounted(() => {
  loadList()
  loadPoets()
})
</script>

<!-- 颜色/字体一律引用 tokens，不在 SFC 里硬编码（规约 §2.3 / §9.4）-->
<style lang="scss" scoped>
.page {
  max-width: $content-max;
  margin: 0 auto;
  padding: 24px 16px;
}

.page-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 16px;
}

// ---- 双栏骨架（§6.3）----
.library-body {
  display: flex;
  align-items: flex-start;
  gap: $spacing-base;
}

.filter-panel {
  width: 220px;
  flex: none;
  position: sticky;
  top: 16px;
}

.filter-field {
  margin-bottom: $spacing-base;

  .filter-label {
    display: block;
    font-size: 12px;
    color: $text-secondary;
    margin-bottom: 6px;
    letter-spacing: 0.5px;
  }

  :deep(.el-select) { width: 100%; }
}

.filter-actions {
  display: flex;
  gap: $spacing-sm;
  padding-top: $spacing-md;
  border-top: 1px dashed $border-basic;

  :deep(.el-button) { flex: 1; margin-left: 0; }
}

.filter-summary {
  font-size: 12px;
  color: $text-secondary;
  text-align: center;
  margin: $spacing-md 0 0;

  strong {
    color: $primary;
    font-weight: 700;
  }
}

.poem-list-wrap {
  flex: 1;
  min-width: 0;
}

// ---- 诗词卡片（§5.6）----
.poem-card {
  position: relative;
  background: $card-bg;
  border: 1px solid $border-basic;
  border-radius: $radius-card;
  padding: 14px 18px;
  margin-bottom: $spacing-md;
  cursor: pointer;
  transition: all 0.25s ease;

  &::before {
    content: '';
    position: absolute;
    inset: 0;
    border-radius: $radius-card;
    background-image: radial-gradient(circle at 1px 1px, rgba(139, 69, 19, 0.03) 1px, transparent 0);
    background-size: 4px 4px;
    pointer-events: none;
  }

  &:hover {
    transform: translateY(-2px);
    box-shadow: 0 6px 18px rgba(139, 69, 19, 0.1);
    border-color: var(--el-color-primary-light-3);
  }

  .poem-head {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: $spacing-base;
  }

  .poem-head-main { min-width: 0; }

  .poem-title {
    font-family: $font-song;
    font-size: 17px;
    font-weight: 700;
    color: var(--el-color-primary-dark-2);
    margin: 0 0 4px;
    letter-spacing: 0.5px;
  }

  .poem-meta {
    font-size: 12px;
    color: $text-secondary;
    margin: 0 0 10px;

    // 分隔点用次级文字色，不用边框色（#d4c4ac 在白底上只有 1.7:1，看不见）；
    // 也不能加 opacity，半透明叠白后同样掉到 3:1 以下。
    .meta-sep {
      margin: 0 4px;
      color: $text-secondary;
    }
  }

  .poem-content {
    font-family: $font-kai;
    font-size: 15px;
    color: $text-primary;
    line-height: 1.9;
    letter-spacing: 1px;
    margin: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .poem-tags {
    margin-top: 10px;
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }

  .poem-actions {
    flex: none;
    display: flex;
    gap: 6px;

    :deep(.el-button) { margin-left: 0; }
  }
}

.list-pagination {
  justify-content: flex-end;
  margin-top: $spacing-lg;
}

// ---- 详情弹窗 ----
.detail-meta {
  color: $text-secondary;
  margin-bottom: $spacing-sm;
}

.detail-content {
  white-space: pre-wrap;
  font-family: $font-kai;
  // 规约 §3.2「Poem 诗词正文」= 15px，全站诗词正文统一这一档，不再单开 16px
  font-size: 15px;
  line-height: 1.9;
  letter-spacing: 1px;
  background: $page-bg;
  border-left: 3px solid $primary-light;
  padding: 12px 16px;
  border-radius: $radius-base;
  margin: 0;
}

.detail-text {
  line-height: 1.8;
  color: $text-regular;
}

.import-hint {
  color: $text-secondary;
  font-size: 13px;
}

.upload-slot {
  color: $text-secondary;
  line-height: 60px;
}
</style>
