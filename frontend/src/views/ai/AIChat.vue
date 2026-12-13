<template>
  <div class="ai-chat">
    <!-- 顶部标题栏 -->
    <div class="chat-header">
      <div class="header-left">
        <h2>AI 诗词助手</h2>
        <el-tag v-if="!aiAvailable" type="info" size="small" effect="plain">AI 暂不可用</el-tag>
        <el-tag v-else type="success" size="small" effect="plain">已就绪</el-tag>
      </div>
      <el-button size="small" text @click="clearAll">清空对话</el-button>
    </div>

    <!-- 消息区 -->
    <div ref="messageArea" class="chat-messages">
      <!-- 空状态 -->
      <div v-if="messages.length === 0" class="empty-hint">
        <div class="empty-emoji">📜</div>
        <p>问问古诗词，AI 会帮你：</p>
        <div class="suggestions">
          <el-button
            v-for="s in quickSuggestions"
            :key="s"
            size="small"
            round
            @click="sendQuick(s)"
          >{{ s }}</el-button>
        </div>
      </div>

      <!-- 消息列表 -->
      <div v-for="(msg, idx) in messages" :key="idx" class="message-row" :class="msg.role">
        <div class="avatar">{{ msg.role === 'user' ? '我' : 'AI' }}</div>
        <div class="bubble">
          <div class="content" v-html="formatContent(msg.content)"></div>
          <div class="meta" v-if="msg.role === 'assistant' && msg.model">
            <span>{{ msg.model }}</span>
          </div>
        </div>
      </div>

      <!-- 正在输入 -->
      <div v-if="loading" class="message-row assistant">
        <div class="avatar">AI</div>
        <div class="bubble typing">
          <span></span><span></span><span></span>
        </div>
      </div>
    </div>

    <!-- 输入区 -->
    <div class="chat-input">
      <el-input
        v-model="input"
        type="textarea"
        :autosize="{ minRows: 2, maxRows: 5 }"
        :disabled="loading"
        maxlength="2000"
        show-word-limit
        placeholder="输入你的问题，比如「李白的《静夜思》表达了什么情感？」"
        @keydown.enter.exact.prevent="handleSend"
      />
      <div class="input-actions">
        <el-button type="primary" :loading="loading" :disabled="!input.trim()" @click="handleSend">发送</el-button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, watch, onMounted, nextTick } from 'vue'

const STORAGE_KEY = 'ai-chat-messages'

function loadMessages() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    if (raw) return JSON.parse(raw)
  } catch { /* 忽略损坏数据 */ }
  return []
}

function saveMessages(msgs) {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(msgs))
  } catch { /* 忽略 quota */ }
}

// 防 XSS：把 & < > " ' 转义，然后 \n 变 <br>
function escapeHtml(text) {
  const d = document.createElement('div')
  d.textContent = text
  return d.innerHTML
}
import { ElMessage } from 'element-plus'
import { aiChat, fetchAiStatus } from '@/api/ai'

// —— 状态探活 ——
const aiAvailable = ref(true)
const aiReason = ref('')

async function checkAiStatus() {
  try {
    const status = await fetchAiStatus()
    aiAvailable.value = !!status?.available
    aiReason.value = status?.reason || ''
  } catch {
    aiAvailable.value = false
  }
}

// —— 对话状态 ——
const messages = ref(loadMessages()) // [{role, content, model?}]
watch(messages, (v) => saveMessages(v), { deep: true })

const input = ref('')
const loading = ref(false)
const messageArea = ref(null)

const quickSuggestions = [
  '帮我分析这首诗',
  '解释一下这个典故',
  '这首诗的作者是谁',
]

function scrollToBottom() {
  nextTick(() => {
    if (messageArea.value) {
      messageArea.value.scrollTop = messageArea.value.scrollHeight
    }
  })
}

function formatContent(text) {
  if (!text) return ''
  // 先 escape 防 XSS，再把 \n 转 <br>
  return escapeHtml(text).replace(/\n/g, '<br>')
}

function sendQuick(text) {
  input.value = text
  handleSend()
}

function clearAll() {
  messages.value = []
  localStorage.removeItem(STORAGE_KEY)
}

async function handleSend() {
  const text = input.value.trim()
  if (!text || loading.value) return

  // 禁用态提示
  if (!aiAvailable.value) {
    ElMessage.warning('AI 助手暂不可用，请稍后再试')
    return
  }

  // 加入用户消息
  messages.value.push({ role: 'user', content: text })
  input.value = ''
  loading.value = true
  scrollToBottom()

  try {
    // 只把最近 10 轮传给后端 —— 后端也有限制，前端截断减少传输
    const history = messages.value.slice(-20).map((m) => ({ role: m.role, content: m.content }))
    const reply = await aiChat({ message: text, history })
    messages.value.push({
      role: 'assistant',
      content: reply?.reply || '（AI 未返回内容）',
      model: reply?.model,
    })
  } catch (e) {
    // 后端 50301 / 网络错误 request.js 已经弹过提示
    // 这里只恢复 loading，不再重复弹
    console.warn('[AIChat] aiChat failed:', e?.message || e)
  } finally {
    loading.value = false
    scrollToBottom()
  }
}

onMounted(checkAiStatus)
</script>

<style lang="scss" scoped>
.ai-chat {
  height: 100%;
  display: flex;
  flex-direction: column;
  max-width: 800px;
  margin: 0 auto;
}

.chat-header {
  flex-shrink: 0;
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding-bottom: 12px;
  border-bottom: 1px solid var(--el-border-color-lighter);

  h2 {
    margin: 0;
    font-size: 18px;
  }

  .header-left {
    display: flex;
    align-items: center;
    gap: 10px;
  }
}

.chat-messages {
  flex: 1;
  overflow-y: auto;
  padding: 16px 0;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.empty-hint {
  text-align: center;
  padding: 40px 20px;
  color: var(--el-text-color-secondary);

  .empty-emoji {
    font-size: 48px;
    margin-bottom: 16px;
  }

  p {
    margin: 0 0 16px;
  }

  .suggestions {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    justify-content: center;
  }
}

.message-row {
  display: flex;
  gap: 10px;
  align-items: flex-start;

  &.user {
    flex-direction: row-reverse;

    .bubble {
      background: var(--el-color-primary-light-9);
    }
  }

  .avatar {
    flex-shrink: 0;
    width: 32px;
    height: 32px;
    border-radius: 50%;
    background: var(--el-color-primary-light-5);
    color: white;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 12px;
    font-weight: 500;
  }

  .bubble {
    max-width: 70%;
    padding: 10px 14px;
    border-radius: 12px;
    background: var(--el-fill-color-lighter);
    line-height: 1.6;
    font-size: 14px;

    .content {
      white-space: pre-wrap;
      word-break: break-word;
    }

    .meta {
      margin-top: 6px;
      font-size: 11px;
      color: var(--el-text-color-placeholder);
    }

    &.typing {
      display: flex;
      gap: 4px;
      padding: 14px;

      span {
        width: 6px;
        height: 6px;
        border-radius: 50%;
        background: var(--el-text-color-placeholder);
        animation: bounce 1.4s infinite ease-in-out both;

        &:nth-child(1) { animation-delay: -0.32s; }
        &:nth-child(2) { animation-delay: -0.16s; }
      }
    }
  }
}

@keyframes bounce {
  0%, 80%, 100% { transform: scale(0); }
  40% { transform: scale(1); }
}

.chat-input {
  flex-shrink: 0;
  border-top: 1px solid var(--el-border-color-lighter);
  padding-top: 12px;
  padding-bottom: 4px;

  .input-actions {
    display: flex;
    justify-content: flex-end;
    margin-top: 8px;
  }
}
</style>
