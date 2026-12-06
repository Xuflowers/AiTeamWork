<template>
  <article
    class="poem-card"
    role="button"
    tabindex="0"
    :aria-label="ariaLabel"
    @click="emit('open', row)"
    @keydown.enter.prevent="emit('open', row)"
    @keydown.space.prevent="emit('open', row)"
  >
    <header class="poem-head">
      <div class="poem-head-main">
        <h3 class="poem-title">{{ row.title }}</h3>
        <p class="poem-meta">
          <span v-for="(part, index) in meta" :key="index">
            <span v-if="index > 0" class="meta-sep">·</span>{{ part }}
          </span>
        </p>
      </div>
      <div v-if="showActions" class="poem-actions" @click.stop>
        <el-button v-if="isAdmin" size="small" text @click.stop="emit('edit', row)">编辑</el-button>
        <el-button v-if="isAdmin" size="small" text @click.stop="emit('remove', row)">删除</el-button>
        <el-button
          v-if="showAddToReview"
          size="small"
          text
          type="primary"
          @click.stop="emit('addToReview', row)"
        >加入复习</el-button>
      </div>
    </header>

    <p v-if="row.content_preview" class="poem-content">{{ row.content_preview }}</p>

    <div v-if="row.tags && row.tags.length" class="poem-tags" @click.stop>
      <el-tag v-for="tag in row.tags" :key="tag" size="small" type="info" effect="plain">
        {{ tag }}
      </el-tag>
    </div>
  </article>
</template>

<script setup>
/**
 * M2 诗词库 —— 单张诗词卡片
 * 负责人：yefan123123
 *
 * 无障碍（B3）：整卡是一个 role="button" + tabindex="0" 的自定义控件，
 * 键盘 Enter / 空格都能打开详情，读屏会读出 title + meta 组成的 aria-label。
 * 卡内的编辑 / 删除按钮有独立焦点，且 @click.stop 不触发整卡点击。
 */
import { computed } from 'vue'
import { metaParts } from '../poem-format'

const props = defineProps({
  row: { type: Object, required: true },
  isAdmin: { type: Boolean, default: false },
  /** 是否已登录（登录用户才显示「加入复习」按钮） */
  isLoggedIn: { type: Boolean, default: false },
})

const emit = defineEmits(['open', 'edit', 'remove', 'addToReview'])

const meta = computed(() => metaParts(props.row))

/** 操作区整体显示条件：管理员（有编辑/删除）或 登录用户（有加入复习） */
const showActions = computed(() => props.isAdmin || props.isLoggedIn)

/** 「加入复习」按钮：登录用户（含管理员）都显示 */
const showAddToReview = computed(() => props.isLoggedIn)

const ariaLabel = computed(() => {
  const title = props.row.title || '未命名'
  const rest = meta.value.join('，')
  return rest ? `${title}，${rest}，按回车查看详情` : `${title}，按回车查看详情`
})
</script>

<style scoped lang="scss">
.poem-card {
  position: relative;
  padding: 14px 18px;
  margin-bottom: $spacing-md;
  background: $card-bg;
  border: 1px solid $border-basic;
  border-radius: $radius-card;
  cursor: pointer;
  transition: all 0.25s ease;
}

/* 纸纹：极淡的圆点，避免纯白卡片显得生硬 */
.poem-card::before {
  content: '';
  position: absolute;
  inset: 0;
  pointer-events: none;
  border-radius: inherit;
  background-image: radial-gradient(circle at 1px 1px, rgba(139, 69, 19, 0.03) 1px, transparent 0);
  background-size: 4px 4px;
}

.poem-card:hover {
  transform: translateY(-2px);
  box-shadow: 0 6px 18px rgba(139, 69, 19, 0.1);
  border-color: var(--el-color-primary-light-3);
}

/* 键盘焦点：与 hover 同等可见，否则键盘用户不知道选中了哪张卡 */
.poem-card:focus-visible {
  outline: 2px solid var(--el-color-primary);
  outline-offset: 2px;
  border-color: var(--el-color-primary-light-3);
}

.poem-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: $spacing-base;
}

.poem-head-main {
  min-width: 0;
}

.poem-title {
  font-family: $font-song;
  font-size: 17px;
  font-weight: 700;
  color: var(--el-color-primary-dark-2);
  margin: 0 0 4px;
  letter-spacing: 0.5px;
}

.poem-meta {
  display: flex;
  flex-wrap: wrap;
  font-size: 12px;
  color: $text-secondary;
  margin: 0 0 10px;
}

/* 窄屏下日期折成两行会撑高整行，单项一律不换行，整行不够就整体换行 */
.poem-meta > span {
  white-space: nowrap;
}

.meta-sep {
  margin: 0 4px;
  color: $text-secondary;
}

/*
 * 正文（B1）：原来 white-space: nowrap 只显示一行，诗词被截成半句。
 * 现在保留正文换行（pre-line）并最多显示 3 行，超出才省略号。
 * 列表接口的 content_preview 只会带首行，多行诗仍需进详情看上阕下阕。
 */
.poem-content {
  display: -webkit-box;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 3;
  overflow: hidden;
  margin: 0;
  font-family: $font-kai;
  font-size: 15px;
  line-height: 1.9;
  letter-spacing: 1px;
  color: $text-primary;
  white-space: pre-line;
}

.poem-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 10px;
}

.poem-actions {
  flex: none;
  display: flex;
  gap: 6px;
}

.poem-actions :deep(.el-button) {
  margin-left: 0;
}

/*
 * 窄屏：标题与操作按钮仍保持同行（按钮只有「编辑 / 删除」两个文字按钮，占宽很窄），
 * 只允许整行在标题过长时换行，避免操作按钮掉到正文上方把卡片切成三段。
 */
@media (max-width: 900px) {
  .poem-head {
    flex-wrap: wrap;
    gap: $spacing-sm;
  }
}

@media (max-width: 600px) {
  .poem-card {
    padding: 12px 14px;
  }

  .poem-content {
    font-size: 14px;
    letter-spacing: 0.5px;
  }
}
</style>
