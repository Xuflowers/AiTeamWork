<template>
  <el-dialog
    :model-value="modelValue"
    :title="title"
    width="620px"
    :close-on-click-modal="true"
    @update:model-value="emit('update:modelValue', $event)"
  >
    <div v-loading="loading" class="detail-body">
      <template v-if="poem">
        <div class="detail-meta">
          <span>{{ poem.poet_name || '佚名' }}</span>
          <template v-if="poem.dynasty">
            <span class="meta-sep">·</span>
            <el-tag size="small" type="info" effect="plain">{{ poem.dynasty }}</el-tag>
          </template>
          <template v-if="updatedText">
            <span class="meta-sep">·</span>
            <span>更新于 {{ updatedText }}</span>
          </template>
        </div>

        <pre class="detail-content">{{ poem.content }}</pre>

        <template v-if="poem.translation">
          <h4 class="detail-heading">译文</h4>
          <p class="detail-text">{{ poem.translation }}</p>
        </template>

        <template v-if="poem.appreciation">
          <h4 class="detail-heading">赏析</h4>
          <p class="detail-text">{{ poem.appreciation }}</p>
        </template>

        <div v-if="poem.tags && poem.tags.length" class="detail-tags">
          <el-tag v-for="tag in poem.tags" :key="tag" size="small" type="info" effect="plain">
            {{ tag }}
          </el-tag>
        </div>
      </template>
      <el-empty v-else description="没有可显示的诗词" />
    </div>

    <template #footer>
      <div class="detail-footer">
        <!-- B7：在详情里直接翻上一首 / 下一首，不用关窗再找卡片 -->
        <div class="detail-nav">
          <el-button size="small" :disabled="!hasPrev" @click="emit('prev')">← 上一首</el-button>
          <span class="detail-position">{{ positionText }}</span>
          <el-button size="small" :disabled="!hasNext" @click="emit('next')">下一首 →</el-button>
        </div>
        <el-button type="primary" plain @click="emit('update:modelValue', false)">关闭</el-button>
      </div>
    </template>
  </el-dialog>
</template>

<script setup>
/**
 * M2 诗词库 —— 诗词详情弹窗（接口 #22）
 * 负责人：yefan123123
 *
 * 正文用 pre 保留原诗换行；上一首 / 下一首在当前页的结果集里游走，
 * 位置文案形如「第 2 / 10 首」。
 */
import { computed } from 'vue'
import { formatDateTime } from '../poem-format'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  poem: { type: Object, default: null },
  loading: { type: Boolean, default: false },
  /** 当前是结果集里的第几条（从 1 开始），0 表示未知 */
  index: { type: Number, default: 0 },
  total: { type: Number, default: 0 },
  hasPrev: { type: Boolean, default: false },
  hasNext: { type: Boolean, default: false },
})

const emit = defineEmits(['update:modelValue', 'prev', 'next'])

const title = computed(() => (props.poem?.title ? `《${props.poem.title}》` : '诗词详情'))

const updatedText = computed(() => {
  const text = formatDateTime(props.poem?.updated_at)
  return text === '-' ? '' : text
})

const positionText = computed(() => {
  if (!props.index || !props.total) return ''
  return `第 ${props.index} / ${props.total} 首`
})
</script>

<style scoped lang="scss">
.detail-body {
  min-height: 80px;
}

.detail-meta {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 4px;
  margin-bottom: $spacing-sm;
  font-size: 13px;
  color: $text-secondary;
}

.meta-sep {
  margin: 0 4px;
}

.detail-content {
  margin: 0;
  padding: 12px 16px;
  font-family: $font-kai;
  font-size: 15px;
  line-height: 1.9;
  letter-spacing: 1px;
  color: $text-primary;
  white-space: pre-wrap;
  background: $page-bg;
  border-left: 3px solid $primary-light;
  border-radius: $radius-base;
}

.detail-heading {
  margin: $spacing-base 0 6px;
  font-family: $font-song;
  font-size: 14px;
  font-weight: 700;
  color: var(--el-color-primary-dark-2);
  letter-spacing: 1px;
}

.detail-text {
  margin: 0 0 $spacing-sm;
  line-height: 1.8;
  color: $text-regular;
}

.detail-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: $spacing-base;
}

.detail-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: $spacing-base;
}

.detail-nav {
  display: flex;
  align-items: center;
  gap: $spacing-sm;
}

.detail-position {
  font-size: 12px;
  color: $text-secondary;
  min-width: 72px;
  text-align: center;
}

@media (max-width: 900px) {
  .detail-footer {
    flex-direction: column;
    align-items: stretch;
    gap: $spacing-md;
  }

  .detail-nav {
    justify-content: space-between;
  }
}
</style>
