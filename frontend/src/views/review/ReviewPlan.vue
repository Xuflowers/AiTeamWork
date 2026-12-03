<!--
  M4 复习模式
  负责人：Xuflowers（我） — feature/m4m6 分支
  后端：GET  /api/v1/review/          — 复习计划列表（支持 ?only_due=true）
        POST /api/v1/review/record/   — 上报答题结果（触发 mastery 计算）
        GET  /api/v1/review/stats/    — 统计
        POST /api/v1/review/init/     — 初始化一批复习项（给 demo 用）
  SPEC 参考：docs/技术规范.md §3.4 掌握度算法 + §4.2 接口 #15-18

  说明：当前后端 user_id 硬编码 1（演示用户），M1 合入后前端不用改。
-->
<template>
  <div class="review-plan">
    <h2>🧠 复习计划</h2>

    <!-- 统计面板 -->
    <el-row :gutter="16" style="margin: 16px 0">
      <el-col :span="6">
        <el-card shadow="hover">
          <div class="stat-label">总复习项</div>
          <div class="stat-value">{{ stats.total }}</div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover">
          <div class="stat-label">🔴 到期</div>
          <div class="stat-value" style="color: #e6a23c">{{ stats.due }}</div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover">
          <div class="stat-label">📈 掌握度均值</div>
          <div class="stat-value" style="color: #67c23a">{{ stats.mastery_avg }}</div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover">
          <div class="stat-label">低掌握（<30）</div>
          <div class="stat-value" style="color: #f56c6c">{{ stats.mastery_dist['0-30'] }}</div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 过滤条 -->
    <div class="filter-bar">
      <el-switch v-model="onlyDue" active-text="仅到期" inactive-text="全部" @change="loadList" />
      <el-select v-model="sort" style="margin-left: 16px" @change="loadList">
        <el-option label="掌握度升序（最低优先）" value="mastery_asc" />
        <el-option label="下次复习时间" value="next_review" />
        <el-option label="错题数降序" value="wrong_count" />
      </el-select>
      <el-button style="margin-left: 16px" @click="initDemo" type="primary">初始化 5 条演示复习项</el-button>
      <el-button @click="loadAll" :loading="loading">刷新</el-button>
    </div>

    <!-- 复习列表 -->
    <el-table :data="items" v-loading="loading" stripe style="width: 100%; margin-top: 16px">
      <el-table-column label="诗词" prop="poem_title" min-width="160" />
      <el-table-column label="诗人" prop="poet_name" width="120" />
      <el-table-column label="错题" prop="wrong_count" width="70" align="center">
        <template #default="{ row }">
          <span :style="{ color: row.wrong_count > row.right_count ? '#f56c6c' : '' }">{{ row.wrong_count }}</span>
        </template>
      </el-table-column>
      <el-table-column label="对题" prop="right_count" width="70" align="center" />
      <el-table-column label="掌握度" width="200">
        <template #default="{ row }">
          <el-progress
            :percentage="row.mastery"
            :color="masteryColor(row.mastery)"
            :stroke-width="14"
            :text-inside="true"
          />
        </template>
      </el-table-column>
      <el-table-column label="下次复习" width="180">
        <template #default="{ row }">
          <el-tag v-if="row.is_due" type="danger">🔴 今日</el-tag>
          <span v-else>{{ formatDate(row.next_review_at) }}</span>
        </template>
      </el-table-column>
      <el-table-column label="模拟答题" width="220">
        <template #default="{ row }">
          <el-button size="small" type="success" @click="mockAnswer(row, true)">答 ✔</el-button>
          <el-button size="small" type="danger" @click="mockAnswer(row, false)" style="margin-left: 4px">答 ✘</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-empty v-if="!loading && items.length === 0" description="暂无复习项，点击上方初始化按钮添加演示数据" />
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import request from '@/api/request'

const items = ref([])
const stats = ref({ total: 0, due: 0, mastery_avg: 0, mastery_dist: {} })
const onlyDue = ref(false)
const sort = ref('mastery_asc')
const loading = ref(false)

function masteryColor(pct) {
  if (pct <= 30) return '#f56c6c'
  if (pct <= 60) return '#e6a23c'
  if (pct <= 80) return '#409eff'
  return '#67c23a'
}

function formatDate(isoStr) {
  const d = new Date(isoStr)
  return `${d.getMonth() + 1}-${d.getDate()}`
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
  // 给 poem_id=1..5 创建初始复习项（M2 诗人还没录入时 poem 可能不存在，后端会报错，这里只演示流程）
  try {
    await request.post('/review/init/', { poem_ids: [1, 2, 3, 4, 5] })
    await loadAll()
    ElMessage.success('初始化请求已发送；若 poem_id 不存在请先录入诗词')
  } catch (e) {
    ElMessage.warning('初始化失败，请确认后端已有 poem 数据')
  }
}

async function mockAnswer(row, isCorrect) {
  await request.post('/review/record/', { poem_id: row.poem, is_correct: isCorrect })
  ElMessage.success(isCorrect ? '✅ 答对！' : '❌ 答错了')
  await loadAll()
}

onMounted(loadAll)
</script>

<style scoped>
.stat-label { color: #909399; font-size: 13px; }
.stat-value { font-size: 28px; font-weight: bold; margin-top: 4px; }
.filter-bar { display: flex; align-items: center; padding: 12px 16px; background: #f5f7fa; border-radius: 6px; }
</style>
