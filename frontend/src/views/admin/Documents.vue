<!--
  资料管理页 · v1.6 RAG 知识库 + 诗词数据导入（仅管理员）

  两类文件走两条链路：
  1. 学习资料（txt/md/pdf/docx）：上传 → 预览正文 → 入库（切块 + 向量化写 Chroma）
     → AI 助手的 search_course_docs 能检索到，回答里标注来源文件名。
  2. 诗词数据（csv/json/txt/md）：上传 → 解析预览 → 导入诗词库
     → 导入的诗词直接出现在「诗词库管理」页，展示效果与手工新增完全一致。

  接口：/api/v1/knowledge/documents*
-->
<template>
  <div class="doc-manage">
    <el-card shadow="never">
      <template #header>
        <div class="card-header">
          <div class="card-title">资料管理</div>
          <div class="header-actions">
            <el-radio-group v-model="uploadKind" size="small">
              <el-radio-button value="DOC">学习资料</el-radio-button>
              <el-radio-button value="POEM">诗词数据</el-radio-button>
            </el-radio-group>
            <el-upload
              :key="uploadKind"
              :show-file-list="false"
              :http-request="onUpload"
              :before-upload="beforeUpload"
              :accept="acceptText"
              :disabled="uploading"
            >
              <el-button type="primary" :loading="uploading">
                上传{{ uploadKind === 'POEM' ? '诗词数据' : '资料' }}
              </el-button>
            </el-upload>
          </div>
        </div>
      </template>

      <el-alert
        v-if="uploadKind === 'DOC' && !health.embedding_configured"
        type="warning"
        :closable="false"
        show-icon
        title="未配置 EMBEDDING_API_KEY"
        description="在 backend/.env 填好向量化密钥后重启 Django，才能入库与检索。"
        class="health-alert"
      />
      <el-alert
        v-else-if="uploadKind === 'DOC' && !health.chroma_ready"
        type="warning"
        :closable="false"
        show-icon
        title="向量库服务未启动"
        :description="`先运行 backend\\_start_chroma.bat（chroma run --port ${health.chroma_port}），再回来入库。`"
        class="health-alert"
      />
      <el-alert
        v-if="uploadKind === 'POEM'"
        type="info"
        :closable="false"
        show-icon
        title="诗词数据文件"
        description="支持 csv / json（列：title、content、poet_name、dynasty…）与 txt / md（每首以《标题》开头，下一行写作者与朝代，空行分隔）。上传后先「解析预览」，确认无误再导入诗词库。"
        class="health-alert"
      />

      <el-table :data="documents" v-loading="loading" style="width: 100%">
        <el-table-column prop="title" label="标题" min-width="160" show-overflow-tooltip />
        <el-table-column prop="original_name" label="文件名" min-width="180" show-overflow-tooltip />
        <el-table-column label="类型" width="130">
          <template #default="{ row }">
            <el-tag v-if="row.kind === 'POEM'" type="warning" effect="plain" size="small">诗词数据</el-tag>
            <el-tag v-else effect="plain" size="small">学习资料</el-tag>
            <span class="ext-text">{{ (row.ext || '').toUpperCase() }}</span>
          </template>
        </el-table-column>
        <el-table-column label="大小" width="90">
          <template #default="{ row }">{{ formatSize(row.size) }}</template>
        </el-table-column>
        <el-table-column label="状态" width="150">
          <template #default="{ row }">
            <template v-if="row.kind === 'POEM'">
              <el-tooltip :content="row.poem_imported ? '可重复导入，同题同文会自动跳过' : '解析预览确认后即可导入诗词库'" placement="top">
                <el-tag :type="row.poem_imported ? 'success' : 'info'" effect="plain">
                  {{ row.poem_imported
                    ? `已导入${row.poem_imported_count ? ` · ${row.poem_imported_count} 首` : ''}`
                    : '待导入' }}
                </el-tag>
              </el-tooltip>
            </template>
            <template v-else>
              <el-tooltip :disabled="!row.error" :content="row.error" placement="top">
                <el-tag :type="row.ingested ? 'success' : 'warning'" effect="plain">
                  {{ row.ingested ? `已入库 · ${row.chunk_count} 块` : (row.error ? '入库失败' : '未入库') }}
                </el-tag>
              </el-tooltip>
            </template>
          </template>
        </el-table-column>
        <el-table-column label="上传时间" width="160">
          <template #default="{ row }">{{ formatTime(row.created_at) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="250" align="center">
          <template #default="{ row }">
            <template v-if="row.kind === 'POEM'">
              <el-button size="small" text @click="onPoemPreview(row)">解析预览</el-button>
              <el-button size="small" type="primary" :loading="importingId === row.id" @click="onPoemPreview(row, true)">
                导入诗词库
              </el-button>
            </template>
            <template v-else>
              <el-button size="small" text @click="onPreview(row)">预览</el-button>
              <el-button
                size="small"
                type="primary"
                :loading="ingestingId === row.id"
                :disabled="!health.embedding_configured || !health.chroma_ready"
                @click="onIngest(row)"
              >
                {{ row.ingested ? '重新入库' : '入库' }}
              </el-button>
            </template>
            <el-button size="small" type="danger" text @click="onDelete(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>

      <el-empty v-if="!loading && documents.length === 0" description="还没有文件，点击右上角上传" />
    </el-card>

    <!-- 学习资料：正文预览 -->
    <el-dialog v-model="previewVisible" :title="`预览 · ${previewTitle}`" width="70%" top="6vh">
      <div v-loading="previewLoading" class="preview-body">
        <pre class="preview-text">{{ previewContent }}</pre>
        <el-text v-if="previewTruncated" type="info" size="small">
          仅显示前 {{ previewChars }} 字，全文共 {{ previewLength }} 字（入库时会使用全文）
        </el-text>
      </div>
    </el-dialog>

    <!-- 诗词数据：解析预览 -->
    <el-dialog
      v-model="poemVisible"
      :title="`解析预览 · ${poemTitle}`"
      width="76%"
      top="6vh"
      :close-on-click-modal="false"
    >
      <div v-loading="poemLoading" class="preview-body">
        <div class="poem-summary">
          <el-tag type="success" effect="plain">可导入 {{ poemStats.valid_count }} 首</el-tag>
          <el-tag type="info" effect="plain">库内已有 {{ poemStats.duplicate_count }} 首</el-tag>
          <el-tag v-if="poemStats.invalid_count" type="warning" effect="plain">
            无效 {{ poemStats.invalid_count }} 条
          </el-tag>
          <el-text type="info" size="small">同题同文的条目导入时会自动跳过</el-text>
        </div>

        <el-table :data="poemItems" max-height="52vh" size="small">
          <el-table-column prop="index" label="#" width="56" />
          <el-table-column prop="title" label="标题" width="140" show-overflow-tooltip />
          <el-table-column prop="poet_name" label="作者" width="90" />
          <el-table-column prop="dynasty" label="朝代" width="70" />
          <el-table-column prop="snippet" label="正文" min-width="220" show-overflow-tooltip />
          <el-table-column label="状态" width="150">
            <template #default="{ row }">
              <el-tag v-if="!row.valid" type="warning" effect="plain">无效：{{ row.reason }}</el-tag>
              <el-tag v-else-if="row.duplicate" type="info" effect="plain">库内已有</el-tag>
              <el-tag v-else type="success" effect="plain">可导入</el-tag>
            </template>
          </el-table-column>
        </el-table>
      </div>

      <template #footer>
        <el-button @click="poemVisible = false">取消</el-button>
        <el-button type="primary" :loading="poemImporting" @click="onPoemImport">确认导入</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  deleteDocument,
  importPoemRows,
  ingestDocument,
  listDocuments,
  previewDocument,
  previewPoemRows,
  uploadDocument,
} from '@/api/knowledge'

const DOC_EXTS = ['.txt', '.md', '.pdf', '.docx']
const POEM_EXTS = ['.csv', '.json', '.txt', '.md']
const MAX_MB = 10
const previewChars = 3000

const documents = ref([])
const health = ref({ embedding_configured: true, chroma_ready: true, chroma_port: 8002 })
const loading = ref(false)
const uploading = ref(false)
const uploadKind = ref('DOC')
const ingestingId = ref(null)

const previewVisible = ref(false)
const previewLoading = ref(false)
const previewTitle = ref('')
const previewContent = ref('')
const previewTruncated = ref(false)
const previewLength = ref(0)

const poemVisible = ref(false)
const poemLoading = ref(false)
const poemImporting = ref(false)
const poemTitle = ref('')
const poemItems = ref([])
const poemStats = ref({ valid_count: 0, duplicate_count: 0, invalid_count: 0 })
const poemDocId = ref(null)
const importingId = ref(null)

const acceptText = computed(() => (uploadKind.value === 'POEM' ? POEM_EXTS : DOC_EXTS).join(','))

async function load() {
  loading.value = true
  try {
    const data = await listDocuments()
    documents.value = data.items
    health.value = data.health
  } catch (err) {
    // 错误提示由 request.js 拦截器统一弹出
  } finally {
    loading.value = false
  }
}

function beforeUpload(file) {
  const name = (file.name || '').toLowerCase()
  const exts = uploadKind.value === 'POEM' ? POEM_EXTS : DOC_EXTS
  if (!exts.some((ext) => name.endsWith(ext))) {
    ElMessage.error(`${uploadKind.value === 'POEM' ? '诗词数据' : '学习资料'}仅支持 ${exts.join(' / ')}`)
    return false
  }
  if (file.size > MAX_MB * 1024 * 1024) {
    ElMessage.error(`文件超过 ${MAX_MB}MB 上限，请拆分后再上传`)
    return false
  }
  return true
}

async function onUpload(options) {
  const form = new FormData()
  form.append('file', options.file)
  form.append('kind', uploadKind.value)
  uploading.value = true
  try {
    await uploadDocument(form)
    ElMessage.success(
      uploadKind.value === 'POEM'
        ? '上传成功，请先「解析预览」再导入诗词库'
        : '上传成功，请先预览确认正文，再点击「入库」'
    )
    await load()
  } catch (err) {
    // 错误提示由拦截器弹出
  } finally {
    uploading.value = false
  }
}

async function onPreview(row) {
  previewTitle.value = row.title
  previewContent.value = ''
  previewTruncated.value = false
  previewLength.value = 0
  previewVisible.value = true
  previewLoading.value = true
  try {
    const data = await previewDocument(row.id)
    previewContent.value = data.content
    previewTruncated.value = data.truncated
    previewLength.value = data.text_length
  } catch (err) {
    previewVisible.value = false
  } finally {
    previewLoading.value = false
  }
}

async function onIngest(row) {
  ingestingId.value = row.id
  try {
    const data = await ingestDocument(row.id)
    ElMessage.success(`入库完成，共 ${data.chunk_count} 块`)
    await load()
  } catch (err) {
    // 失败原因由拦截器提示，后端同时把原因写进记录的 error 字段
    await load()
  } finally {
    ingestingId.value = null
  }
}

/**
 * 打开解析预览。openImport=true 时（点列表上的「导入诗词库」）预览打开后
 * 直接触发导入，让管理员少点一次；导入前仍能看到将导入的条目。
 */
async function onPoemPreview(row, openImport = false) {
  poemDocId.value = row.id
  poemTitle.value = row.title
  poemItems.value = []
  poemStats.value = { valid_count: 0, duplicate_count: 0, invalid_count: 0 }
  poemVisible.value = true
  poemLoading.value = true
  try {
    const data = await previewPoemRows(row.id)
    poemItems.value = data.items
    poemStats.value = {
      valid_count: data.valid_count,
      duplicate_count: data.duplicate_count,
      invalid_count: data.invalid_count,
    }
  } catch (err) {
    if (!openImport) poemVisible.value = false
    return
  } finally {
    poemLoading.value = false
  }
  if (openImport) await onPoemImport()
}

async function onPoemImport() {
  if (!poemDocId.value) return
  poemImporting.value = true
  importingId.value = poemDocId.value
  try {
    const data = await importPoemRows(poemDocId.value)
    ElMessage.success(
      `导入完成：新增 ${data.created} 条，跳过重复 ${data.skipped} 条，失败 ${data.failed} 条`
    )
    poemVisible.value = false
    await load()
  } catch (err) {
    // 错误提示由拦截器弹出
  } finally {
    poemImporting.value = false
    importingId.value = null
  }
}

async function onDelete(row) {
  try {
    await ElMessageBox.confirm(
      `确定删除「${row.title}」吗？${row.kind === 'POEM' ? '已导入的诗词不会随之删除。' : '向量与原始文件一并删除。'}`,
      '确认删除',
      { confirmButtonText: '删除', cancelButtonText: '取消', type: 'warning' }
    )
  } catch {
    return // 用户取消
  }

  try {
    await deleteDocument(row.id)
    ElMessage.success('已删除')
    await load()
  } catch (err) {
    // 错误提示由拦截器弹出
  }
}

function formatSize(bytes) {
  if (!bytes) return '-'
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`
}

function formatTime(iso) {
  if (!iso) return '-'
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  const pad = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`
}

onMounted(load)
</script>

<style lang="scss" scoped>
.doc-manage {
  padding: 16px;
}

.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.header-actions {
  display: flex;
  align-items: center;
  gap: 12px;
}

.card-title {
  font-family: "STSong", "SimSun", serif;
  font-size: 15px;
  font-weight: 700;
  color: var(--el-color-primary);
}

.health-alert {
  margin-bottom: 12px;
}

.ext-text {
  margin-left: 6px;
  font-size: 12px;
  color: #8a7a66;
}

.preview-body {
  min-height: 120px;
}

.preview-text {
  margin: 0 0 8px;
  max-height: 62vh;
  overflow-y: auto;
  white-space: pre-wrap;
  word-break: break-word;
  font-family: "STSong", "SimSun", serif;
  font-size: 14px;
  line-height: 1.8;
  color: #4a3f35;
}

.poem-summary {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 10px;
}
</style>
