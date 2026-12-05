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

    <div v-loading="loading" class="level-grid">
      <el-card
        v-for="level in levels"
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

      <el-empty
        v-if="!loading && !failed && levels.length === 0"
        description="暂无可用关卡（诗词库不足 5 首）"
      />
      <el-empty
        v-if="!loading && failed"
        description="关卡加载失败，请稍后重试"
      />
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { fetchLevels, fetchRecords } from '@/api/challenge'

const router = useRouter()

const levels = ref([])
const meta = ref({ questions_per_level: 5, pass_score: 60 })
const summary = ref({ total: 0, passed_count: 0, best_score: 0 })
const loading = ref(false)
const failed = ref(false)

async function load() {
  loading.value = true
  failed.value = false
  try {
    // 关卡列表与成绩汇总并行取；汇总失败不影响关卡展示
    const [levelData, recordData] = await Promise.all([
      fetchLevels(),
      fetchRecords().catch(() => null),
    ])
    levels.value = levelData.list || []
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
    // 失败与「诗词不足」是两种状态，不能混为一谈。
    // 错误提示由 api/request.js 的响应拦截器统一弹出，这里不重复提示。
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
  padding: $spacing-xl $spacing-base;
}

.page-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: $spacing-sm;
  margin-bottom: $spacing-lg;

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

.level-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
  gap: $spacing-base;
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
