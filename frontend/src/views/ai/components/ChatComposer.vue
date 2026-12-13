<!--
  输入区（多行输入 + 发送 + 字数）

  负责人：yefan123123（v1.5 T2.2）
  职责：只管输入这一块。发送逻辑在页面里，本组件只把文本抛上去。

  为什么不用 el-input type="textarea"：
  el-input 会自己包一层 .el-textarea，跟页面 flex 高度抢空间，且 Enter 的行为
  要靠 @keydown 拦；这里直接用原生 textarea，Enter 发送 / Shift+Enter 换行 一眼可见。
-->
<template>
  <div class="chat-composer">
    <label class="sr-only" for="ai-chat-input">输入你的问题</label>
    <textarea
      id="ai-chat-input"
      ref="textareaRef"
      class="composer-input"
      :value="modelValue"
      :disabled="disabled"
      :maxlength="maxlength"
      :placeholder="placeholder"
      rows="2"
      @input="onInput"
      @keydown.enter.exact.prevent="emitSend"
    ></textarea>

    <div class="composer-foot">
      <span class="counter" :class="{ 'is-limit': (modelValue || '').length >= maxlength }">
        {{ (modelValue || '').length }} / {{ maxlength }}
      </span>
      <span class="tips">Enter 发送 · Shift + Enter 换行</span>
      <el-button
        type="primary"
        class="send-btn"
        :loading="loading"
        :disabled="disabled || !(modelValue || '').trim()"
        @click="emitSend"
      >发送</el-button>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'

const props = defineProps({
  modelValue: { type: String, default: '' },
  /** 发送中 / AI 不可用 / 无会话 时禁用整块 */
  disabled: { type: Boolean, default: false },
  loading: { type: Boolean, default: false },
  /** 与后端 #24 的 message 上限一致（2000） */
  maxlength: { type: Number, default: 2000 },
  placeholder: { type: String, default: '输入你的问题，比如「李白的《静夜思》表达了什么情感？」' },
})

const emit = defineEmits(['update:modelValue', 'send'])

const textareaRef = ref(null)

function onInput(event) {
  emit('update:modelValue', event.target.value)
}

// 空文本不发；disabled 时不发（按钮已禁用，Enter 路径也要挡）
function emitSend() {
  if (props.disabled || props.loading) return
  if (!String(props.modelValue || '').trim()) return
  emit('send')
}

defineExpose({
  focus() {
    textareaRef.value?.focus()
  },
})
</script>

<style lang="scss" scoped>
.chat-composer {
  flex-shrink: 0;
  border-top: 1px solid $border-basic;
  padding: 10px 0 4px;
  background: transparent;
}

.composer-input {
  width: 100%;
  min-height: 56px;
  max-height: 132px;
  padding: 10px 12px;
  border: 1px solid $border-dark;
  border-radius: $radius-base;
  background: #fff;
  font-family: $font-ui;
  font-size: 14px;
  line-height: 1.7;
  color: $text-primary;
  resize: none;
  outline: none;
  transition: border-color 0.2s ease, box-shadow 0.2s ease;

  &:focus {
    border-color: $primary;
    box-shadow: 0 0 0 2px rgba(139, 69, 19, 0.12);
  }

  &:disabled {
    background: #f7f3ec;
    color: $text-secondary;
    cursor: not-allowed;
  }

  &::placeholder {
    color: $text-placeholder;
  }
}

.composer-foot {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 8px;
}

.counter,
.tips {
  font-size: 12px;
  color: $text-secondary;
}

.counter.is-limit {
  color: $danger;
  font-weight: 600;
}

// 提示文字在小屏会让按钮被挤出去，窄屏隐藏（Enter 的行为仍写在里头没变）
.tips {
  margin-left: auto;
}

.send-btn {
  flex-shrink: 0;
  min-width: 76px;
}

@media (max-width: 720px) {
  .tips { display: none; }
  .counter { margin-left: auto; }
}

.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  padding: 0;
  margin: -1px;
  overflow: hidden;
  clip: rect(0, 0, 0, 0);
  white-space: nowrap;
  border: 0;
}
</style>
