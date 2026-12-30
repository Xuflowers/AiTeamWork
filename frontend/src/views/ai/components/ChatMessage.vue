<!--
  单条消息气泡

  负责人：yefan123123（v1.5 T2.2）
  职责：渲染一条消息（用户 / AI），含模型名、错误态、失败重试按钮。

  安全：正文一律走文本插值，**不用 v-html**。
  原实现 `text.replace(/\n/g,'<br>')` 后交给 v-html —— 模型输出里出现 `<img onerror=...>`
  就会被浏览器当标签执行（大模型输出是不可信输入，还有 prompt 注入风险）。
  现在改用 CSS `white-space: pre-wrap` 保留换行，渲染结果一样，且不可能被注入。
-->
<template>
  <div class="message-row" :class="message.role">
    <div class="avatar" aria-hidden="true">{{ message.role === 'user' ? '我' : 'AI' }}</div>

    <div class="bubble" :class="{ 'is-error': !!message.error }">
      <!-- 错误态：只显示给人看的一句话 + 重试，不显示原始报文 -->
      <template v-if="message.error">
        <p class="error-text">{{ message.error }}</p>
        <button v-if="retryable" type="button" class="retry-btn" @click="$emit('retry', message)">
          重新提问
        </button>
      </template>

      <!-- 过程：工具调用步骤 + 当前状态（v1.6 MCP 对话） -->
      <ul v-if="message.steps?.length" class="steps">
        <li v-for="(step, index) in message.steps" :key="`${step.name}-${index}`" :class="{ done: step.done }">
          <span class="dot" aria-hidden="true">{{ step.done ? '✓' : '…' }}</span>
          <span>{{ step.label }}{{ step.done ? '已完成' : '进行中' }}</span>
        </li>
      </ul>
      <p v-if="message.status" class="status">{{ message.status }}…</p>

      <!-- 正常态：纯文本插值 -->
      <p v-else-if="!message.error" class="content" :class="{ streaming: message.streaming }">{{ message.content }}</p>

      <div v-if="message.role === 'assistant' && (message.model || message.toolsUsed?.length)" class="meta">
        <span v-if="message.model">{{ message.model }}</span>
        <span v-if="message.toolsUsed?.length">工具：{{ message.toolsUsed.join('、') }}</span>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  /** {id, role: 'user'|'assistant', content, model, error, at} */
  message: { type: Object, required: true },
  /** 是否显示「重新提问」—— 只有最后一条失败消息才给，避免旧错误也能点 */
  retryable: { type: Boolean, default: false },
})

defineEmits(['retry'])

const NOT_RETRYABLE = ['限流', '太频繁']
const retryable = computed(() => {
  if (!props.retryable) return false
  return !NOT_RETRYABLE.some((word) => String(props.message?.error || '').includes(word))
})
</script>

<style lang="scss" scoped>
.message-row {
  display: flex;
  gap: 10px;
  align-items: flex-start;

  &.user {
    flex-direction: row-reverse;

    .bubble {
      background: $primary-bg;
      border-color: $border-dark;
    }
  }
}

.avatar {
  flex-shrink: 0;
  width: 32px;
  height: 32px;
  border-radius: 50%;
  background: $primary-light;
  color: #fff;
  display: flex;
  align-items: center;
  justify-content: center;
  font-family: $font-kai;
  font-size: 12px;
  font-weight: 500;
}

.bubble {
  max-width: min(70%, 560px);
  padding: 10px 14px;
  border: 1px solid $border-light;
  border-radius: 12px;
  background: $card-bg;
  box-shadow: var(--shadow-sm, 0 1px 3px rgba(139, 69, 19, 0.05));
  font-size: 14px;
  line-height: 1.7;
  color: $text-primary;

  &.is-error {
    background: #fdf3f3;
    border-color: rgba(139, 26, 26, 0.3);
  }
}

.content {
  margin: 0;
  // 保留模型输出里的换行与缩进，等价于原来的 <br> 替换，但不会被当 HTML 解析
  white-space: pre-wrap;
  word-break: break-word;
}

.error-text {
  margin: 0;
  font-size: 13px;
  line-height: 1.6;
  color: $danger;
}

.retry-btn {
  margin-top: 8px;
  padding: 4px 10px;
  border: 1px solid $danger;
  border-radius: $radius-base;
  background: transparent;
  color: $danger;
  font-family: inherit;
  font-size: 12px;
  cursor: pointer;
  transition: background 0.2s ease;
  min-height: 26px;

  &:hover {
    background: rgba(139, 26, 26, 0.08);
  }

  &:focus-visible {
    outline: 2px solid $danger;
    outline-offset: 2px;
  }
}

.meta {
  margin-top: 6px;
  font-family: $font-mono;
  font-size: 12px;
  color: $text-placeholder;
}

/* 工具调用过程：每行一个工具，完成后打勾 */
.steps {
  margin: 0 0 8px;
  padding: 0;
  list-style: none;
  font-size: 13px;
  color: $text-secondary;

  li {
    display: flex;
    align-items: center;
    gap: 6px;
    line-height: 1.8;
  }

  .dot {
    width: 14px;
    text-align: center;
    color: $text-placeholder;
  }

  li.done .dot {
    color: $success;
  }
}

/* 等待首个 token 时的状态提示 */
.status {
  margin: 0;
  font-size: 13px;
  color: $text-secondary;
}
</style>
