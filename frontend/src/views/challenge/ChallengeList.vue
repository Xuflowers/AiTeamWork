<!--
  M3 闯关 —— 关卡列表（票 #24）
  负责人：willow-yo
  规约：docs/渲染风格规约.md §5.5 卡片、§4.2 主容器 1200px、§4.1 间距令牌

  注：§6.4 描述的是答题页（单题卡片、680px），不是本页；本页是关卡网格。
-->
<template>
  <div class="page">
    <header class="page-header">
      <div class="header-main">
        <h2>🎯 闯关模式</h2>
        <p class="subtitle">
          每关 {{ meta.questions_per_level }} 题，{{ meta.pass_score }} 分即可通关
        </p>
      </div>
      <el-button link type="primary" @click="goRecords">查看成绩明细 →</el-button>
      <div class="summary-bar">
        <span class="summary-item">已挑战 <strong>{{ summary.total }}</strong> 关</span>
        <span class="summary-item">
          已通关 <strong class="text-ok">{{ summary.passed_count }}</strong> 关
        </span>
        <span class="summary-item">最高分 <strong>{{ summary.best_score }}</strong></span>
      </div>
    </header>

    <!-- 网格区：flex-1 撑满 + 超出分页 -->
    <div v-loading="loading" class="level-area">
      <div v-if="paginatedLevels.length > 0" class="level-grid">
        <el-card
          v-for="level in paginatedLevels"
          :key="level.level_index"
          class="level-card"
          :class="{ 'is-passed': level.passed }"
          @click="enterLevel(level)"
        >
          <div class="level-head">
            <span class="level-name">{{ level.name }}</span>
            <el-tag v-if="level.passed" type="success" size="small" effect="plain">已通关</el-tag>
            <el-tag
              v-else-if="level.attempted"
              type="warning"
              size="small"
              effect="plain"
            >未通关</el-tag>
          </div>

          <div class="level-meta">
            <span class="meta-item">难度 {{ '★'.repeat(level.difficulty) }}</span>
            <span class="meta-item">{{ level.question_count }} 题</span>
            <span class="meta-item">满分 {{ level.max_score }}</span>
          </div>

          <div class="level-score">
            <span class="score-label">历史最高</span>
            <span
              class="score-value"
              :class="{ 'score-pass': level.passed }"
            >{{ level.best_score }}</span>
          </div>
        </el-card>
      </div>

      <el-empty
        v-if="!loading && !failed && levels.length === 0"
        description="暂无可用关卡（诗词库不足 5 首）"
      />
      <el-empty
        v-if="!loading && failed"
        description="关卡加载失败，请稍后重试"
      />

      <!-- 底部分页（前端 slice，后端接口无分页）-->
      <div v-if="totalPages > 1" class="list-pagination">
        <el-pagination
          background
          layout="prev, pager, next"
          :page-size="pagination.page_size"
          :total="levels.length"
          v-model:current-page="pagination.page"
          small
        />
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { fetchLevels, fetchRecords } from '@/api/challenge'

const router = useRouter()

const levels = ref([])
const meta = ref({ questions_per_level: 5, pass_score: 60 })
const summary = ref({ total: 0, passed_count: 0, best_score: 0 })
const loading = ref(false)
const failed = ref(false)

// 前端分页（willow-yo 的关卡接口不支持分页，levels 是动态计算的）
const pagination = reactive({
  page: 1,
  page_size: 15,  // 一页 15 关（实测视口刚好放满）
})
const totalPages = computed(() =>
  Math.ceil(levels.value.length / pagination.page_size)
)
const paginatedLevels = computed(() => {
  const start = (pagination.page - 1) * pagination.page_size
  return levels.value.slice(start, start + pagination.page_size)
})

async function load() {
  loading.value = true
  failed.value = false
  try {
    const [levelData, recordData] = await Promise.all([
      fetchLevels(),
      fetchRecords().catch(() => null),
    ])
    levels.value = levelData.list || []
    pagination.page = 1  // 数据刷新重置
    meta.value = {
      questions_per_level: levelData.questions_per_level ?? 5,
      pass_score: levelData.pass_score ?? 60,
    }
    if (recordData) {
      summary.value = {
        total: recordData.total ?? 0,
        passed_count: recordData.passed_count ?? 0,
        best_score: recordData.best_score ?? 0,
      }
    }
  } catch (error) {
    failed.value = true
    levels.value = []
  } finally {
    loading.value = false
  }
}

onMounted(load)

function enterLevel(level) {
  router.push(`/challenge/${level.level_index}`)
}

function goRecords() {
  router.push('/challenge/records')
}
</script>

<style lang="scss" scoped>
.page {
  max-width: $content-max;
  margin: 0 auto;
  padding: $spacing-base;
  height: calc(100vh - #{$header-height} - 16px);
  overflow: hidden;       // 页面级禁滚动
  display: flex;
  flex-direction: column;
}

.page-header {
  flex-shrink: 0;         // header 不收缩
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: $spacing-sm;
  margin-bottom: $spacing-md;

  .header-main {
    flex: 1;
    min-width: 0;
  }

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

  .summary-bar {
    flex-basis: 100%;
    display: flex;
    flex-wrap: wrap;
    gap: $spacing-lg;
    margin-top: $spacing-md;
    padding: $spacing-md $spacing-base;
    background: $sidebar-bg;
    border-radius: $radius-base;

    .summary-item {
      font-size: 14px;
      color: $text-secondary;

      strong {
        font-family: $font-song;
        font-size: 24px;
        font-weight: 700;
        color: $text-primary;
      }

      .text-ok {
        color: $success;
      }
    }
  }
}

// ---- 关卡区：flex-1 撑满 + 底部分页 ----
.level-area {
  flex: 1;
  min-height: 0;          // 关键：让内部 overflow 生效
  display: flex;
  flex-direction: column;
  overflow: hidden;
}
.level-grid {
  flex: 1;
  min-height: 0;
  overflow-y: auto;       // 网格内部滚动（非分页时兜底）
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
  gap: $spacing-base;
  align-content: start;
}
.list-pagination {
  flex-shrink: 0;
  padding: 10px 8px 4px;
  display: flex;
  justify-content: center;
}

.level-card {
  border-left: 4px solid $primary;
  cursor: pointer;

  &.is-passed {
    border-left-color: $success;
  }
}

.level-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: $spacing-md;

  .level-name {
    font-family: $font-song;
    font-size: 17px;
    color: $text-primary;
    font-weight: 600;
  }
}

.level-meta {
  display: flex;
  flex-wrap: wrap;
  gap: $spacing-md;
  margin-bottom: $spacing-md;

  .meta-item {
    font-size: 12px;
    color: $text-secondary;
  }
}

.level-score {
  display: flex;
  align-items: baseline;
  gap: $spacing-sm;

  .score-label {
    font-size: 12px;
    color: $text-secondary;
  }

  .score-value {
    font-family: $font-song;
    font-size: 22px;
    font-weight: 700;
    color: $text-regular;

    &.score-pass {
      color: $success;
    }
  }
}
</style>
