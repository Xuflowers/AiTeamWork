<!--
  M3 闯关 —— 关卡列表（票 #24）
  负责人：willow-yo
  规约：docs/渲染风格规约.md §6.4、§5.6
-->
<template>
  <div class="page challenge-list-page">
    <header class="page-header">
      <h2>🎯 闯关模式</h2>
      <p class="subtitle">每关 5 题，每题 20 分，60 分即可通关</p>
    </header>

    <div v-loading="loading" class="level-grid">
      <div
        v-for="level in levels"
        :key="level.level_index"
        class="level-card"
        :class="{ 'is-passed': level.passed }"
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
      </div>

      <el-empty
        v-if="!loading && levels.length === 0"
        description="暂无可用关卡（诗词库不足 5 首）"
      />
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { fetchLevels } from '@/api/challenge'

const levels = ref([])
const loading = ref(false)

async function load() {
  loading.value = true
  try {
    const data = await fetchLevels()
    levels.value = data.list || []
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<style lang="scss" scoped>
.page { max-width: 1000px; margin: 0 auto; padding: 24px 16px; }

.page-header {
  margin-bottom: 20px;

  h2 {
    font-family: $font-song;
    color: $text-primary;
    margin: 0 0 6px;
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
  gap: 16px;
  min-height: 160px;
}

.level-card {
  background: $card-bg;
  border: 1px solid $border-basic;
  border-left: 4px solid $primary;
  border-radius: $radius-card;
  padding: 16px 18px;
  transition: box-shadow $ease;

  &:hover {
    box-shadow: var(--shadow-md, 0 2px 8px rgba(139, 69, 19, 0.06));
  }

  &.is-passed {
    border-left-color: $success;
  }
}

.level-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 10px;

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
  gap: 10px;
  margin-bottom: 12px;

  .meta-item {
    font-size: 12px;
    color: $text-secondary;
  }
}

.level-score {
  display: flex;
  align-items: baseline;
  gap: 8px;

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
