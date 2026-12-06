<template>
  <aside class="filter-panel" :class="{ 'is-open': open }">
    <el-card shadow="never" class="filter-card">
      <template #header>
        <div class="filter-head">
          <span class="filter-title">筛选</span>
          <button
            type="button"
            class="filter-toggle"
            :aria-expanded="open ? 'true' : 'false'"
            @click="open = !open"
          >
            {{ open ? '收起' : '展开' }}
          </button>
        </div>
      </template>

      <div class="filter-body">
        <div class="filter-field">
          <label class="filter-label" for="poem-filter-keyword">关键词</label>
          <el-input
            id="poem-filter-keyword"
            :model-value="filters.keyword"
            placeholder="标题或正文"
            clearable
            @update:model-value="set('keyword', $event)"
            @keyup.enter="emit('query')"
            @clear="emit('query')"
          />
        </div>

        <div class="filter-field">
          <label class="filter-label" for="poem-filter-dynasty">朝代</label>
          <el-select
            id="poem-filter-dynasty"
            :model-value="filters.dynasty"
            placeholder="全部朝代"
            clearable
            @update:model-value="set('dynasty', $event)"
          >
            <el-option v-for="item in dynasties" :key="item" :label="item" :value="item" />
          </el-select>
        </div>

        <div class="filter-field">
          <label class="filter-label" for="poem-filter-poet">诗人</label>
          <el-select
            id="poem-filter-poet"
            :model-value="filters.poet"
            placeholder="全部诗人"
            filterable
            clearable
            @update:model-value="set('poet', $event)"
          >
            <el-option
              v-for="poet in poets"
              :key="poet.id"
              :label="poet.name"
              :value="poet.id"
            />
          </el-select>
        </div>

        <div class="filter-field">
          <label class="filter-label" for="poem-filter-tag">标签</label>
          <el-select
            id="poem-filter-tag"
            :model-value="filters.tag"
            placeholder="全部标签"
            filterable
            allow-create
            default-first-option
            clearable
            @update:model-value="set('tag', $event)"
          >
            <el-option v-for="tag in tagOptions" :key="tag" :label="tag" :value="tag" />
          </el-select>
        </div>

        <div class="filter-actions">
          <el-button type="primary" plain @click="emit('query')">查询</el-button>
          <el-button @click="emit('reset')">重置</el-button>
        </div>

        <p class="filter-summary">
          共 <strong>{{ total }}</strong> 首 · {{ activeCount }} 个筛选条件
        </p>
      </div>
    </el-card>
  </aside>
</template>

<script setup>
/**
 * M2 诗词库 —— 左侧筛选面板
 * 负责人：yefan123123
 *
 * 只负责收集筛选条件并向上抛事件，请求与地址栏同步都在 PoemList.vue。
 * 窄屏（<=900px）下折叠成「筛选 / 展开」一行，避免 220px 固定宽度把列表挤扁。
 */
import { ref } from 'vue'
import { DYNASTY_OPTIONS } from '@/api/poems'

const props = defineProps({
  filters: { type: Object, required: true },
  poets: { type: Array, default: () => [] },
  tagOptions: { type: Array, default: () => [] },
  total: { type: Number, default: 0 },
  activeCount: { type: Number, default: 0 },
})

const emit = defineEmits(['filter', 'query', 'reset'])

// 窄屏折叠状态；宽屏时 CSS 让 .filter-body 恒显示，这个状态不生效
const open = ref(true)
const dynasties = DYNASTY_OPTIONS

function set(key, value) {
  emit('filter', { key, value: value ?? '' })
}
</script>

<style scoped lang="scss">
.filter-panel {
  width: 220px;
  flex: none;
  position: sticky;
  top: 16px;
}

.filter-card :deep(.el-card__header) {
  padding: 12px 16px;
}

.filter-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: $spacing-sm;
}

.filter-title {
  font-family: $font-song;
  font-size: 15px;
  font-weight: 700;
  color: var(--el-color-primary-dark-2);
  letter-spacing: 1px;
}

/* 仅窄屏出现 */
.filter-toggle {
  display: none;
  align-items: center;
  justify-content: center;
  min-width: 48px;
  min-height: 26px;
  padding: 4px 10px;
  font-family: $font-ui;
  font-size: 12px;
  color: $primary;
  background: transparent;
  border: 1px solid $border-basic;
  border-radius: $radius-base;
  cursor: pointer;
}

.filter-toggle:hover {
  border-color: $primary-light;
}

.filter-field {
  margin-bottom: $spacing-base;
}

.filter-label {
  display: block;
  font-size: 12px;
  color: $text-secondary;
  margin-bottom: 6px;
  letter-spacing: 0.5px;
}

.filter-field :deep(.el-select) {
  width: 100%;
}

.filter-actions {
  display: flex;
  gap: $spacing-sm;
  padding-top: $spacing-md;
  border-top: 1px dashed $border-basic;
}

.filter-actions :deep(.el-button) {
  flex: 1;
  margin-left: 0;
}

.filter-summary {
  margin: $spacing-md 0 0;
  font-size: 12px;
  color: $text-secondary;
  text-align: center;
}

.filter-summary strong {
  color: $primary;
  font-weight: 700;
}

@media (max-width: 900px) {
  .filter-panel {
    width: 100%;
    position: static;
  }

  .filter-toggle {
    display: inline-flex;
  }

  .filter-body {
    display: none;
  }

  .filter-panel.is-open .filter-body {
    display: block;
  }
}
</style>
