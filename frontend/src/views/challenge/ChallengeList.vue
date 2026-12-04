<!--
  M3 闯关 —— 关卡列表（票 #24）
  负责人：willow-yo
  规约：docs/渲染风格规约.md §5.5 卡片、§6.4 布局、§4.2 主容器 1200px
-->
<template>
  <div class="page challenge-list-page">
    <header class="page-header">
      <h2>🎯 闯关模式</h2>
      <p class="subtitle">每关 {{ meta.questions_per_level }} 题，{{ meta.pass_score }} 分即可通关</p>
    </header>

    <div v-loading="loading" class="level-grid">
      <el-card
        v-for="level in levels"
        :key="level.level_index"
        class="level-card"
        :class="{ 'is-passed': level.passed }"
        shadow="never"
      >
        <div class="level-head">
          <span class="level-name">{{ level.name }}</span>
          <el-tag v-if="level.passed" type="success" size="small" effect="plain">已通关</el-tag>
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
import { ElMessage } from 'element-plus'
import { fetchLevels } from '@/api/challenge'

const levels = ref([])
const meta = ref({ questions_per_level: 5, pass_score: 60 })
const loading = ref(false)
const failed = ref(false)

async function load() {
  loading.value = true
  failed.value = false
  try {
    const data = await fetchLevels()
    levels.value = data.list || []
    meta.value = {
      questions_per_level: data.questions_per_level ?? 5,
      pass_score: data.pass_score ?? 60,
    }
  } catch (error) {
    // 失败与「诗词不足」是两种状态，不能混为一谈
    failed.value = true
    levels.value = []
    ElMessage.error('关卡加载失败，请稍后重试')
  } finally {
    loading.value = false
  }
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
  margin-bottom: $spacing-lg;

  h2 {
    font-family: $font-song;
    color: $text-primary;
    margin: 0 0 $spacing-sm;
  }

  .subtitle {
    color: $text-secondary;
    font-size: 13px;
    margin: 0;
  }
}

.level-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
  gap: $spacing-base;
  min-height: 160px;
}

.level-card {
  border-left: 4px solid $primary;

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
