<!--
  M4 复习计划
  负责人：Xuflowers（我）
  规约：docs/渲染风格规约.md §6.5 页面布局
-->
<template>
  <div class="page review-page">
    <h2>🧠 复习计划</h2>

    <!-- 统计面板（§6.5 按掌握度区间分色）---->
    <el-row :gutter="16" class="stat-row">
      <el-col :span="6">
        <div class="stat-card">
          <div class="stat-label">总复习项</div>
          <div class="stat-value">{{ stats.total }}</div>
        </div>
      </el-col>
      <el-col :span="6">
        <div class="stat-card stat-danger">
          <div class="stat-label">🔴 今日到期</div>
          <div class="stat-value">{{ stats.due }}</div>
        </div>
      </el-col>
      <el-col :span="6">
        <div class="stat-card stat-warning">
          <div class="stat-label">📈 掌握度均值</div>
          <div class="stat-value">{{ stats.mastery_avg }}</div>
        </div>
      </el-col>
      <el-col :span="6">
        <div class="stat-card stat-ok">
          <div class="stat-label">低掌握（&lt;30）</div>
          <div class="stat-value">{{ stats.mastery_dist['0-30'] }}</div>
        </div>
      </el-col>
    </el-row>

    <!-- 过滤条 ---->
    <div class="filter-bar">
      <el-switch v-model="onlyDue" active-text="仅到期" inactive-text="全部" @change="loadList" />
      <el-select v-model="sort" class="sort-select" @change="loadList">
        <el-option label="掌握度升序（最低优先）" value="mastery_asc" />
        <el-option label="下次复习时间" value="next_review" />
        <el-option label="错题数降序" value="wrong_count" />
      </el-select>
      <el-button type="primary" plain class="start-review-btn" @click="goPlay">
        ▶ 开始复习（{{ stats.due }} 首到期）
      </el-button>
      <el-button type="primary" @click="initDemo">初始化演示数据</el-button>
      <el-button @click="loadAll" :loading="loading">刷新</el-button>
    </div>

    <!-- 复习列表（§5.10 表格规范）---->
    <el-card>
      <el-table :data="items" v-loading="loading" stripe style="width: 100%">
        <el-table-column label="诗词" prop="poem_title" min-width="160">
          <template #default="{ row }">
            <span class="poem-title-cell">{{ row.poem_title || `#${row.poem}` }}</span>
          </template>
        </el-table-column>
        <el-table-column label="诗人" prop="poet_name" width="120" />
        <el-table-column label="错题" prop="wrong_count" width="70" align="center">
          <template #default="{ row }">
            <span :class="{ 'text-danger': row.wrong_count > row.right_count }">{{ row.wrong_count }}</span>
          </template>
        </el-table-column>
        <el-table-column label="对题" prop="right_count" width="70" align="center" class-name="text-ok" />
        <el-table-column label="掌握度" width="200">
          <template #default="{ row }">
            <el-progress
              :percentage="row.mastery"
              :color="masteryColor(row.mastery)"
              :stroke-width="12"
              :text-inside="true"
            />
          </template>
        </el-table-column>
        <el-table-column label="下次复习" width="180">
          <template #default="{ row }">
            <el-tag v-if="row.is_due" type="danger">🔴 今日</el-tag>
            <span v-else class="muted">{{ formatDate(row.next_review_at) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="模拟答题" width="220">
          <template #default="{ row }">
            <el-button size="small" type="primary" @click="mockAnswer(row, true)">答 ✔</el-button>
            <el-button size="small" @click="mockAnswer(row, false)" style="margin-left: 6px;">答 ✘</el-button>
          </template>
        </el-table-column>
      </el-table>
      <el-empty v-if="!loading && items.length === 0" description="暂无复习项" />
    </el-card>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import request from '@/api/request'

const router = useRouter()

const items = ref([])
const stats = ref({
  total: 0, due: 0, mastery_avg: 0,
  mastery_dist: { '0-30': 0, '31-60': 0, '61-80': 0, '81-100': 0 },
})
const onlyDue = ref(false)
const sort = ref('mastery_asc')
const loading = ref(false)

// §6.5 掌握度颜色映射
function masteryColor(pct) {
  if (pct <= 30) return '#8b1a1a'  // 朱砂红 — 紧急
  if (pct <= 60) return '#b8860b'  // 琥珀 — 需加强
  if (pct <= 80) return '#2d8b4f'  // 松绿 — 良好
  return '#8b4513'                 // 赭石 — 精通
}

function formatDate(isoStr) {
  const d = new Date(isoStr)
  return `${d.getMonth() + 1}月${d.getDate()}日`
}

async function loadList() {
  loading.value = true
  const params = { sort: sort.value }
  if (onlyDue.value) params.only_due = 'true'
  try {
    items.value = await request.get('/review/', { params })
  } finally {
    loading.value = false
  }
}

async function loadStats() {
  stats.value = await request.get('/review/stats/')
}

async function loadAll() {
  await Promise.all([loadList(), loadStats()])
}

async function initDemo() {
  try {
    // 动态取现有诗词 ID，避免硬编码 [1,2,3,4,5] 可能不存在
    const poemData = await request.get('/poems/', { params: { page_size: 10 } })
    const ids = (poemData.list || []).map(p => p.id)
    if (!ids.length) { ElMessage.warning('诗词库为空，请先导入诗词'); return }
    const n = Math.min(5, ids.length)
    await request.post('/review/init/', { poem_ids: ids.slice(0, n) })
    await loadAll()
    ElMessage.success(`已初始化 ${n} 首诗词的复习项`)
  } catch (e) {
    ElMessage.warning('初始化失败，请确认诗词库有数据')
  }
}

function goPlay() {
  const dueCount = stats.value.due
  if (dueCount === 0) {
    ElMessage.info('今天没有到期的复习项 🎉')
    return
  }
  router.push('/review/play')
}

async function mockAnswer(row, isCorrect) {
  await request.post('/review/record/', { poem_id: row.poem, is_correct: isCorrect })
  ElMessage.success(isCorrect ? '✅ 答对！' : '❌ 答错了')
  await loadAll()
}

onMounted(loadAll)
</script>

<style lang="scss" scoped>
// ---- 页面骨架 ----
.page { max-width: 1200px; margin: 0 auto; padding: 24px 16px; }

// ---- 统计面板（§6.5 分色）----
.stat-row { margin-bottom: 16px; }
.stat-card {
  background: #fff;
  border: 1px solid $border-basic;
  border-radius: $radius-card;
  box-shadow: var(--shadow-md, 0 2px 8px rgba(139,69,19,0.06));
  padding: 16px 20px;
  border-left: 4px solid $primary-light;
  .stat-label { font-size: 13px; color: $text-secondary; font-family: $font-ui; }
  .stat-value { font-family: $font-song; font-size: 28px; font-weight: 700; color: $text-primary; margin-top: 4px; }
  &.stat-danger  { border-left-color: $danger;  .stat-value { color: $danger; } }
  &.stat-warning { border-left-color: $warning; .stat-value { color: $warning; } }
  &.stat-ok      { border-left-color: $success; .stat-value { color: $success; } }
}

// ---- 过滤条 ----
.filter-bar {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 16px;
  background: $sidebar-bg;
  border-radius: $radius-base;
  margin-bottom: 16px;
  flex-wrap: wrap;         // 空间不够自动换行，不挤按钮
  .sort-select { width: 200px; }
  .start-review-btn {
    margin-left: auto;     // 开始复习按钮靠右，不被其他元素挤
  }
}

// ---- 表格单元 ----
.poem-title-cell { font-family: $font-kai; font-size: 14px; color: $text-primary; }
.text-danger { color: $danger; font-weight: 600; }
.text-ok { color: $success; }
.muted { color: $text-secondary; font-size: 12px; }
</style>
