<!--
  M3 闯关 —— 我的闯关成绩（票 #27）
  负责人：willow-yo
  规约：docs/渲染风格规约.md §5.10 表格、§4.2 主容器、§2.3 主题令牌
-->
<template>
  <div class="page">
    <header class="page-header">
      <div class="header-main">
        <h2>📊 我的闯关成绩</h2>
        <p class="subtitle">共挑战 {{ summary.total }} 关，通关 {{ summary.passed_count }} 关</p>
      </div>
      <el-button link @click="goBack">← 返回闯关</el-button>
    </header>

    <el-row :gutter="16" class="stat-row">
      <el-col :span="8">
        <div class="stat-card">
          <div class="stat-label">已挑战</div>
          <div class="stat-value">{{ summary.total }}</div>
        </div>
      </el-col>
      <el-col :span="8">
        <div class="stat-card stat-ok">
          <div class="stat-label">已通关</div>
          <div class="stat-value">{{ summary.passed_count }}</div>
        </div>
      </el-col>
      <el-col :span="8">
        <div class="stat-card stat-primary">
          <div class="stat-label">最高分</div>
          <div class="stat-value">{{ summary.best_score }}</div>
        </div>
      </el-col>
    </el-row>

    <el-card>
      <el-table v-loading="loading" :data="records" stripe style="width: 100%">
        <el-table-column label="关卡" width="120">
          <template #default="{ row }">第 {{ row.level_index + 1 }} 关</template>
        </el-table-column>
        <el-table-column label="分数" width="120">
          <template #default="{ row }">
            <span class="score" :class="{ 'score-pass': row.passed }">
              {{ row.score }} / {{ row.max_score }}
            </span>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="120">
          <template #default="{ row }">
            <el-tag v-if="row.passed" type="success" size="small" effect="plain">已通关</el-tag>
            <el-tag v-else type="warning" size="small" effect="plain">未通关</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="首次记录" min-width="180">
          <template #default="{ row }">{{ formatTime(row.created_at) }}</template>
        </el-table-column>
        <el-table-column label="最后作答" min-width="180">
          <template #default="{ row }">{{ formatTime(row.updated_at) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="110">
          <template #default="{ row }">
            <el-button size="small" link type="primary" @click="retry(row)">再闯一次</el-button>
          </template>
        </el-table-column>
      </el-table>

      <el-empty
        v-if="!loading && !failed && records.length === 0"
        description="还没有闯关记录"
      />
      <el-empty
        v-if="!loading && failed"
        description="成绩加载失败，请稍后重试"
      />
    </el-card>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { fetchRecords } from '@/api/challenge'

const router = useRouter()

const records = ref([])
const summary = ref({ total: 0, passed_count: 0, best_score: 0 })
const loading = ref(false)
const failed = ref(false)

async function load() {
  loading.value = true
  failed.value = false
  try {
    const data = await fetchRecords()
    records.value = data.list || []
    summary.value = {
      total: data.total ?? 0,
      passed_count: data.passed_count ?? 0,
      best_score: data.best_score ?? 0,
    }
  } catch (error) {
    // 错误提示由 request.js 拦截器统一弹出，这里只切到失败态
    failed.value = true
    records.value = []
  } finally {
    loading.value = false
  }
}

function formatTime(iso) {
  if (!iso) return '—'
  const date = new Date(iso)
  const pad = (n) => String(n).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(date.getHours())}:${pad(date.getMinutes())}`
}

function retry(row) {
  router.push(`/challenge/${row.level_index}`)
}

function goBack() {
  router.push('/challenge')
}

onMounted(load)
</script>

<style lang="scss" scoped>
.page {
  max-width: $content-max;
  margin: 0 auto;
  padding: $spacing-xl $spacing-base;
}

.page-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  margin-bottom: $spacing-lg;

  h2 {
    font-family: $font-song;
    color: $text-primary;
    margin: 0 0 $spacing-sm;
  }

  .subtitle {
    color: $text-secondary;
    font-size: 14px;
    margin: 0;
  }
}

.stat-row {
  margin-bottom: $spacing-base;
}

.stat-card {
  background: $card-bg;
  border: 1px solid $border-basic;
  border-left: 4px solid $primary-light;
  border-radius: $radius-card;
  padding: $spacing-base $spacing-lg;

  .stat-label {
    font-size: 14px;
    color: $text-secondary;
  }

  .stat-value {
    font-family: $font-song;
    font-size: 24px;
    font-weight: 700;
    color: $text-primary;
    margin-top: $spacing-xs;
  }

  &.stat-ok {
    border-left-color: $success;
    .stat-value { color: $success; }
  }

  &.stat-primary {
    border-left-color: $primary;
    .stat-value { color: $primary; }
  }
}

.score {
  font-family: $font-song;
  color: $text-regular;

  &.score-pass {
    color: $success;
    font-weight: 700;
  }
}
</style>
