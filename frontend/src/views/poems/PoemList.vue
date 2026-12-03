<template>
  <div class="poem-library">
    <div class="page-head">
      <h2>📜 {{ isAdmin ? '诗词库管理' : '诗词库' }}</h2>
      <div class="head-actions">
        <el-button v-if="isAdmin" type="primary" @click="openCreate">+ 新增诗词</el-button>
        <el-button v-if="isAdmin" @click="importVisible = true">批量导入</el-button>
      </div>
    </div>

    <!-- 筛选条：接口 #4 支持 dynasty / poet / tag / keyword 四个筛选维度 -->
    <div class="filter-bar">
      <el-input
        v-model="filters.keyword"
        placeholder="搜索标题或正文"
        clearable
        style="width: 220px"
        @keyup.enter="reload"
        @clear="reload"
      />
      <el-select v-model="filters.dynasty" placeholder="朝代" clearable style="width: 130px" @change="reload">
        <el-option v-for="d in DYNASTY_OPTIONS" :key="d" :label="d" :value="d" />
      </el-select>
      <el-select v-model="filters.poet" placeholder="诗人" clearable filterable style="width: 150px" @change="reload">
        <el-option v-for="p in poets" :key="p.id" :label="p.name" :value="p.id" />
      </el-select>
      <el-input
        v-model="filters.tag"
        placeholder="标签，如 思乡"
        clearable
        style="width: 140px"
        @keyup.enter="reload"
        @clear="reload"
      />
      <el-button type="primary" @click="reload">查询</el-button>
      <el-button @click="resetFilters">重置</el-button>
    </div>

    <!-- 列表 -->
    <el-table :data="items" v-loading="loading" stripe style="width: 100%; margin-top: 16px">
      <el-table-column label="标题" prop="title" min-width="180">
        <template #default="{ row }">
          <el-link type="primary" @click="openDetail(row)">{{ row.title }}</el-link>
        </template>
      </el-table-column>
      <el-table-column label="诗人" prop="poet_name" width="120">
        <template #default="{ row }">{{ row.poet_name || '佚名' }}</template>
      </el-table-column>
      <el-table-column label="朝代" prop="dynasty" width="110">
        <template #default="{ row }">
          <el-tag v-if="row.dynasty" size="small">{{ row.dynasty }}</el-tag>
          <span v-else>-</span>
        </template>
      </el-table-column>
      <el-table-column label="标签" min-width="180">
        <template #default="{ row }">
          <el-tag v-for="t in row.tags" :key="t" size="small" type="info" style="margin-right: 4px">{{ t }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="更新时间" width="170">
        <template #default="{ row }">{{ formatDateTime(row.updated_at) }}</template>
      </el-table-column>
      <el-table-column v-if="isAdmin" label="操作" width="150" fixed="right">
        <template #default="{ row }">
          <el-button size="small" @click="openEdit(row)">编辑</el-button>
          <el-button size="small" type="danger" @click="confirmDelete(row)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-empty v-if="!loading && items.length === 0" description="没有符合条件的诗词" />

    <el-pagination
      v-model:current-page="filters.page"
      v-model:page-size="filters.size"
      :page-sizes="[10, 20, 50]"
      :total="total"
      layout="total, sizes, prev, pager, next"
      style="margin-top: 16px; justify-content: flex-end"
      @current-change="loadList"
      @size-change="reload"
    />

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

    <!-- 详情弹窗（普通用户也能看） -->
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

    <!-- 批量导入弹窗：G12 -->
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
  // 列表接口不带正文，编辑前取整条记录：直接用行数据里没有 content，故查一次列表详情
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

// ---------- 删除（F4：二次确认 + 提示关联复习记录） ----------
async function confirmDelete(row) {
  let reviewCount = 0
  try {
    // 先取一次详情拿到 review_items 数量？后端删除时才返回，这里只能先给出通用提示
    reviewCount = 0
  } catch (e) {
    reviewCount = 0
  }
  const tip = reviewCount
    ? `《${row.title}》还关联着 ${reviewCount} 条复习记录，删除后会一并移除，确定继续？`
    : `确定删除《${row.title}》吗？删除后不可恢复，关联的闯关与复习记录会一并清理。`
  try {
    await ElMessageBox.confirm(tip, '删除确认', {
      type: 'warning',
      confirmButtonText: '确定删除',
      cancelButtonText: '取消',
    })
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

<style scoped>
.poem-library { padding: 4px 8px; }
.page-head { display: flex; align-items: center; justify-content: space-between; }
.filter-bar { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; padding: 12px 16px; background: #f5f7fa; border-radius: 6px; }
/* 表格里的标签默认是 #909399 配 #f4f4f5 底（约 2.6:1），
   在 1440 宽度下几乎看不清；把文字色压深，达到 4.5:1 的无障碍对比度要求 */
.poem-library :deep(.el-tag) { --el-tag-text-color: #4a4f57; }
.poem-library :deep(.el-tag--primary) { --el-tag-text-color: #1568bd; }
.detail-meta { color: #909399; margin-bottom: 8px; }
.detail-content { white-space: pre-wrap; font-family: inherit; font-size: 16px; line-height: 1.9; background: #fafafa; padding: 12px; border-radius: 6px; }
.detail-text { line-height: 1.8; color: #606266; }
.import-hint { color: #909399; font-size: 13px; }
.upload-slot { color: #909399; line-height: 60px; }
</style>
