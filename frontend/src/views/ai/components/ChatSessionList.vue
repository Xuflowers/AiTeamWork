<!--
  AI 对话页 —— 左侧会话列表

  负责人：yefan123123（v1.5 T2.2）
  职责：只负责把会话渲染成可点、可删的列表；分组建模在 ai-session.js，页面只传数据。
-->
<template>
  <nav class="session-list" aria-label="对话记录">
    <div class="session-head">
      <h3 class="session-title">对话记录</h3>
      <el-button
        type="primary"
        size="small"
        class="new-btn"
        @click="$emit('create')"
      >+ 新建对话</el-button>
    </div>

    <div class="session-scroll">
      <!-- 空态：还没聊过 -->
      <p v-if="sessions.length === 0" class="session-empty">
        还没有对话，点「新建对话」或直接在右侧提问就行。
      </p>

      <!-- 按今天 / 昨天 / 更早分组，空组不渲染 -->
      <div v-for="group in groups" :key="group.key" class="session-group">
        <p class="group-label">{{ group.label }}</p>
        <ul class="group-items">
          <li
            v-for="item in group.items"
            :key="item.id"
            class="session-row"
            :class="{ 'is-active': item.id === activeId }"
          >
            <button
              type="button"
              class="session-main"
              :aria-current="item.id === activeId ? 'true' : undefined"
              :title="item.title"
              @click="$emit('select', item.id)"
            >
              <span class="row-title">{{ item.title }}</span>
              <span class="row-preview">{{ previewOf(item) }}</span>
              <span class="row-time">{{ formatSessionTime(item.updatedAt) }}</span>
            </button>
            <button
              type="button"
              class="session-del"
              :aria-label="`删除对话「${item.title}」`"
              title="删除这段对话"
              @click.stop="$emit('remove', item.id)"
            >×</button>
          </li>
        </ul>
      </div>
    </div>

    <p class="session-foot">
      记录只存在这台设备的浏览器里，换设备看不到，也不会同步到云端。
    </p>
  </nav>
</template>

<script setup>
import { computed } from 'vue'
import { groupSessionsByDay, previewOf, formatSessionTime } from '../ai-session'

const props = defineProps({
  /** 已排序的会话数组（最近聊过的在前） */
  sessions: { type: Array, default: () => [] },
  /** 当前选中的会话 id */
  activeId: { type: String, default: '' },
})

defineEmits(['create', 'select', 'remove'])

// 分组每次重算：会话的 updatedAt 会随每次提问变化，缓存反而容易显示到旧分组里
const groups = computed(() => groupSessionsByDay(props.sessions))
</script>

<style lang="scss" scoped>
.session-list {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
  background: $sidebar-bg;
  border-right: 1px solid $border-basic;
}

.session-head {
  flex-shrink: 0;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 12px 12px 10px;
  border-bottom: 1px solid $border-light;
}

.session-title {
  margin: 0;
  font-family: $font-song;
  font-size: 14px;
  font-weight: 700;
  color: $text-primary;
  letter-spacing: 0.5px;
}

.new-btn {
  flex-shrink: 0;
  padding: 6px 10px;
  font-size: 12px;
}

.session-scroll {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 8px 8px 12px;
}

.session-empty {
  margin: 16px 8px;
  font-size: 12px;
  line-height: 1.7;
  color: $text-secondary;
}

.group-label {
  margin: 12px 6px 6px;
  font-size: 12px;
  font-weight: 600;
  color: $text-secondary;
  letter-spacing: 1px;
}

.group-items {
  list-style: none;
  margin: 0;
  padding: 0;
}

.session-row {
  position: relative;
  display: flex;
  align-items: stretch;
  border-radius: $radius-base;
  transition: background 0.2s ease;

  &:hover,
  &:focus-within {
    background: $hover-bg;
  }

  &.is-active {
    background: #fff;
    box-shadow: inset 3px 0 0 $primary;
  }
}

.session-main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 8px 10px;
  border: none;
  background: transparent;
  text-align: left;
  cursor: pointer;
  font: inherit;
  color: inherit;
  border-radius: $radius-base;

  &:focus-visible {
    outline: 2px solid $primary;
    outline-offset: -2px;
  }
}

.row-title {
  display: block;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 13px;
  font-weight: 500;
  color: $text-primary;

  .is-active & {
    color: $primary;
  }
}

.row-preview {
  display: block;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 12px;
  color: $text-secondary;
}

.row-time {
  display: block;
  font-size: 12px;
  color: $text-placeholder;
}

.session-del {
  flex-shrink: 0;
  width: 26px;
  margin: 4px 4px 4px 0;
  border: none;
  border-radius: $radius-base;
  background: transparent;
  color: $text-secondary;
  font-size: 15px;
  line-height: 1;
  cursor: pointer;
  opacity: 0;
  transition: opacity 0.2s ease, color 0.2s ease;

  &:hover {
    color: $danger;
    background: rgba(139, 26, 26, 0.08);
  }

  &:focus-visible {
    opacity: 1;
    outline: 2px solid $primary;
    outline-offset: 1px;
  }

  .session-row:hover &,
  .session-row:focus-within & {
    opacity: 1;
  }
}

// 触屏没有 hover，删除按钮常显，否则永远点不到
@media (hover: none) {
  .session-del { opacity: 1; }
}

.session-foot {
  flex-shrink: 0;
  margin: 0;
  padding: 8px 12px 10px;
  border-top: 1px solid $border-light;
  font-size: 12px;
  line-height: 1.6;
  color: $text-secondary;
}
</style>
