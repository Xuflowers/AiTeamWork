<!--
  AI 诗词助手对话页

  负责人：yefan123123（v1.5 T2.2）
  规格：docs/agents/v1.5-task-breakdown.md:70 —— 会话列表、输入框、降级态、加载态。

  本页只做编排：会话数据结构、localStorage 存取、分组建模都在 ./ai-session.js（纯函数，可单测），
  三块 UI 拆成 components/ 下的 ChatSessionList / ChatMessage / ChatComposer。

  相对上一版修掉的问题：
  1. 没有会话列表 —— 一刷新内容全丢，也没法在多段对话之间切换；
  2. history 里混进了本次提问 —— 后端组装顺序是 system → history → 本次 message，
     同一句话被传了两遍，模型会当成"上一条对话"顺着自己再编一遍；
  3. `v-html` + `replace(/\n/g,'<br>')` —— 模型输出当 HTML 渲染，`<img onerror=...>` 会被执行；
  4. 失败时什么都没发生 —— 用户只看到拦截器弹一下就没了，不知道自己这条为什么空着；
  5. 「清空对话」只清内存，不写回 localStorage（本版改为清空当前会话并落盘）。
-->
<template>
  <div class="ai-chat" :class="{ 'is-panel-open': panelOpen }">
    <!-- 左：会话列表 -->
    <aside class="chat-aside">
      <ChatSessionList
        :sessions="sessions"
        :active-id="activeId"
        @create="handleCreate"
        @select="handleSelect"
        @remove="handleRemove"
      />
    </aside>

    <!-- 右：对话主体 -->
    <section class="chat-main" @click="closePanelOnMain">
      <header class="chat-header">
        <div class="header-left">
          <button
            type="button"
            class="panel-toggle"
            :aria-expanded="panelOpen ? 'true' : 'false'"
            aria-label="展开或收起对话记录"
            @click="panelOpen = !panelOpen"
          >☰</button>
          <h2 class="chat-title">AI 诗词助手</h2>
          <el-tag v-if="!aiAvailable" type="info" size="small" effect="plain">AI 暂不可用</el-tag>
          <el-tag v-else type="success" size="small" effect="plain">已就绪</el-tag>
        </div>
        <div class="header-right">
          <el-button size="small" text :disabled="messages.length === 0" @click="handleClear">
            清空当前对话
          </el-button>
        </div>
      </header>

      <!-- 降级态：说明为什么发不出去，而不是让用户对着灰按钮猜 -->
      <el-alert
        v-if="!aiAvailable"
        class="fallback-alert"
        type="warning"
        :closable="false"
        show-icon
        title="AI 助手暂不可用"
        :description="aiReason || '密钥未配置或上游服务超时。其他功能不受影响。'"
      />

      <!-- 消息区 -->
      <div
        ref="messageArea"
        class="chat-messages"
        role="log"
        aria-live="polite"
        aria-label="对话内容"
      >
        <!-- 空态 -->
        <div v-if="messages.length === 0 && !loading" class="empty-hint">
          <p class="empty-title">问问古诗词，AI 会帮你</p>
          <div class="suggestions">
            <el-button
              v-for="item in quickSuggestions"
              :key="item"
              size="small"
              round
              :disabled="!aiAvailable"
              @click="sendQuick(item)"
            >{{ item }}</el-button>
          </div>
        </div>

        <!-- 消息列表：最后一条失败时给「重新提问」 -->
        <ChatMessage
          v-for="(msg, index) in messages"
          :key="msg.id || index"
          :message="msg"
          :retryable="index === messages.length - 1 && !!msg.error"
          @retry="handleRetry"
        />

        <!-- 正在输入 -->
        <div v-if="loading" class="typing-row">
          <div class="typing-avatar" aria-hidden="true">AI</div>
          <div class="typing-bubble" aria-label="AI 正在输入">
            <span></span><span></span><span></span>
          </div>
        </div>
      </div>

      <!-- 输入区 -->
      <ChatComposer
        ref="composerRef"
        v-model="input"
        :disabled="!aiAvailable"
        :loading="loading"
        @send="handleSend"
      />
    </section>
  </div>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { fetchAiStatus } from '@/api/ai'
import { streamChat, toolLabel } from '@/api/chat'
import {
  DEFAULT_TITLE,
  MAX_MESSAGE_LEN,
  buildHistory,
  createMessage,
  createSession,
  describeChatError,
  loadSessions,
  pickStartupSessionId,
  saveSessions,
  sortSessions,
  titleFromText,
  trimMessages,
} from './ai-session'
import ChatSessionList from './components/ChatSessionList.vue'
import ChatMessage from './components/ChatMessage.vue'
import ChatComposer from './components/ChatComposer.vue'

// —————————————————— 会话状态 ——————————————————

const sessions = ref([])
const activeId = ref('')
const input = ref('')
const loading = ref(false)
const panelOpen = ref(false)
const messageArea = ref(null)
const composerRef = ref(null)

const activeSession = computed(
  () => sessions.value.find((item) => item.id === activeId.value) || null,
)
const messages = computed(() => activeSession.value?.messages || [])

const quickSuggestions = [
  '帮我分析这首诗',
  '解释一下这个典故',
  '这首诗的作者是谁',
]

/** 落盘。写失败（隐私模式 / 配额满）只提示一次，不反复骚扰。 */
const storageWarned = ref(false)
function persist() {
  const ok = saveSessions(sessions.value)
  if (!ok && !storageWarned.value) {
    storageWarned.value = true
    ElMessage.warning('浏览器本地存储不可用，这次对话刷新后会丢失')
  }
}

/** 按 updatedAt 重排，刚聊过的排到最前（与左侧列表顺序一致）。 */
function resort() {
  sessions.value = sortSessions(sessions.value)
}

/** 取当前会话；没有就建一个，保证输入框永远有地方落消息。 */
function ensureSession() {
  if (activeSession.value) return activeSession.value
  const session = createSession()
  sessions.value = [session, ...sessions.value]
  activeId.value = session.id
  return session
}

function handleCreate() {
  // 已有空会话就直接跳过去，不堆积一串「新的对话」
  const blank = sessions.value.find((item) => item.messages.length === 0)
  if (blank) {
    activeId.value = blank.id
  } else {
    const session = createSession()
    sessions.value = [session, ...sessions.value]
    activeId.value = session.id
    persist()
  }
  panelOpen.value = false
  nextTick(() => composerRef.value?.focus())
}

function handleSelect(id) {
  if (!id || id === activeId.value) {
    panelOpen.value = false
    return
  }
  activeId.value = id
  panelOpen.value = false
  nextTick(scrollToBottom)
}

async function handleRemove(id) {
  const target = sessions.value.find((item) => item.id === id)
  if (!target) return
  try {
    await ElMessageBox.confirm(
      `确定删除「${target.title}」这段对话吗？删除后不可恢复。`,
      '删除对话',
      { confirmButtonText: '删除', cancelButtonText: '取消', type: 'warning' },
    )
  } catch {
    return // 用户取消，静默返回
  }
  sessions.value = sessions.value.filter((item) => item.id !== id)
  if (activeId.value === id) {
    activeId.value = sessions.value[0]?.id || ''
  }
  persist()
  ElMessage.success('已删除')
}

function handleClear() {
  const session = activeSession.value
  if (!session) return
  session.messages = []
  session.title = DEFAULT_TITLE
  session.updatedAt = Date.now()
  persist()
  ElMessage.success('已清空当前对话')
  nextTick(() => composerRef.value?.focus())
}

// —————————————————— AI 探活 ——————————————————

const aiAvailable = ref(true)
const aiReason = ref('')

async function checkAiStatus() {
  try {
    const status = await fetchAiStatus()
    aiAvailable.value = !!status?.available
    aiReason.value = status?.reason || ''
  } catch {
    aiAvailable.value = false
    aiReason.value = ''
  }
}

// —————————————————— 发消息 ——————————————————

function scrollToBottom() {
  nextTick(() => {
    const area = messageArea.value
    if (area) area.scrollTop = area.scrollHeight
  })
}

// 消息变多、或进入/退出 loading 时都跟着滚到底
watch(
  () => [messages.value.length, loading.value],
  () => scrollToBottom(),
)

function sendQuick(text) {
  input.value = text
  handleSend()
}

function handleSend() {
  const text = String(input.value || '').trim()
  if (!text || loading.value) return
  if (!aiAvailable.value) {
    ElMessage.warning('AI 助手暂不可用，请稍后再试')
    return
  }
  if (text.length > MAX_MESSAGE_LEN) {
    ElMessage.warning(`一次最多 ${MAX_MESSAGE_LEN} 字，请分段提问`)
    return
  }
  input.value = ''
  sendQuestion(text)
}

/**
 * 真正发一次提问。
 *
 * history 必须在把本次提问 push 进 messages **之前**取 —— 后端的组装顺序是
 * system → history → 本次 user message，混进去就等于同一句话问了两遍。
 */
async function sendQuestion(text) {
  const session = ensureSession()
  const history = buildHistory(session.messages)

  session.messages.push(createMessage('user', text))
  if (session.title === DEFAULT_TITLE) session.title = titleFromText(text)
  session.updatedAt = Date.now()
  resort()

  // 先放出占位的空回答气泡，token 到了往里追加，用户能看到逐字输出
  session.messages.push(
    createMessage('assistant', '', { streaming: true, status: '正在准备', steps: [] }),
  )
  // 取回响应式代理再改字段，直接改原始对象不会触发视图更新
  const reply = session.messages[session.messages.length - 1]

  loading.value = true
  scrollToBottom()

  try {
    const result = await streamChat({
      message: text,
      history,
      poemId: session.poemId || undefined,
      onEvent(event) {
        if (event.type === 'status') {
          reply.status = event.message || ''
        } else if (event.type === 'tool_start') {
          reply.steps.push({ name: event.name, label: toolLabel(event.name), done: false })
          reply.status = ''
        } else if (event.type === 'tool_end') {
          const step = reply.steps.find((item) => item.name === event.name && !item.done)
          if (step) step.done = true
        } else if (event.type === 'token') {
          reply.content += event.content || ''
          reply.status = ''
        }
        scrollToBottom()
      },
    })
    reply.content = result.answer || reply.content || '（AI 没有返回内容）'
    reply.toolsUsed = result.toolsUsed
  } catch (err) {
    // 拦截器不在 fetch 链路里，这里统一把原因挂到气泡上
    reply.content = ''
    reply.error = describeChatError(err)
  } finally {
    reply.streaming = false
    reply.status = ''
    session.messages = trimMessages(session.messages)
    session.updatedAt = Date.now()
    loading.value = false
    resort()
    persist()
    scrollToBottom()
  }
}

/**
 * 重发最后一条失败的提问。
 *
 * 只对最后一条失败消息开放（列表里给 retryable），所以失败气泡与其前面的
 * 那条用户提问必然是连续的两条尾部消息，一起截掉再重发即可，
 * 不会误删更早的上下文。
 */
function handleRetry(errorMessage) {
  const session = activeSession.value
  if (!session || loading.value) return

  const list = session.messages
  const errorIndex = list.findIndex((item) => item.id === errorMessage?.id)
  if (errorIndex < 0) return

  let userIndex = -1
  for (let i = errorIndex - 1; i >= 0; i -= 1) {
    if (list[i].role === 'user' && !list[i].error) {
      userIndex = i
      break
    }
  }
  if (userIndex < 0) return

  const question = list[userIndex].content
  list.splice(userIndex)
  session.updatedAt = Date.now()
  sendQuestion(question)
}

// —————————————————— 启动 ——————————————————

/** 窄屏浮层的两个收起手势：Esc、或点一下右侧对话区。 */
function onKeydown(event) {
  if (event.key === 'Escape' && panelOpen.value) panelOpen.value = false
}

function closePanelOnMain(event) {
  // 点 ☰ 自己不算「点开对话区」，否则刚展开就被这条冒泡关掉
  if (event?.target?.closest?.('.panel-toggle')) return
  if (panelOpen.value) panelOpen.value = false
}

onMounted(() => {
  sessions.value = loadSessions()
  // 落到「最近真正聊过的那段」，而不是只点开没说话的空会话（会显得记录丢了）
  activeId.value = pickStartupSessionId(sessions.value)
  if (!activeId.value) handleCreateQuiet()
  checkAiStatus()
  scrollToBottom()
  window.addEventListener('keydown', onKeydown)
})

onBeforeUnmount(() => {
  window.removeEventListener('keydown', onKeydown)
})

/** 首次进入没有历史时先建一个空会话，但不要因为「打开页面」就写盘。 */
function handleCreateQuiet() {
  const session = createSession()
  sessions.value = [session]
  activeId.value = session.id
}
</script>

<style lang="scss" scoped>
.ai-chat {
  height: 100%;
  min-height: 0;
  display: flex;
  gap: 12px;
}

.chat-aside {
  flex-shrink: 0;
  width: 208px;
  height: 100%;
  min-height: 0;
  border-radius: $radius-card;
  overflow: hidden;
  box-shadow: var(--shadow-sm, 0 1px 3px rgba(139, 69, 19, 0.05));
}

.chat-main {
  flex: 1;
  min-width: 0;
  height: 100%;
  min-height: 0;
  display: flex;
  flex-direction: column;
  background: $card-bg;
  border: 1px solid $border-basic;
  border-radius: $radius-card;
  box-shadow: var(--shadow-sm, 0 1px 3px rgba(139, 69, 19, 0.05));
  padding: 12px 16px 8px;
}

.chat-header {
  flex-shrink: 0;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding-bottom: 10px;
  border-bottom: 1px solid $border-light;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.chat-title {
  margin: 0;
  font-family: $font-song;
  font-size: 17px;
  font-weight: 700;
  color: $text-primary;
  letter-spacing: 0.5px;
  white-space: nowrap;
}

.panel-toggle {
  display: none;
  width: 32px;
  height: 32px;
  flex-shrink: 0;
  border: 1px solid $border-dark;
  border-radius: $radius-base;
  background: #fff;
  color: $text-regular;
  font-size: 14px;
  line-height: 1;
  cursor: pointer;

  &:focus-visible {
    outline: 2px solid $primary;
    outline-offset: 2px;
  }
}

.fallback-alert {
  flex-shrink: 0;
  margin-top: 10px;
}

.chat-messages {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 14px;
  padding: 14px 2px;
}

.empty-hint {
  margin: auto;
  padding: 24px 12px;
  text-align: center;
}

.empty-title {
  margin: 0 0 14px;
  font-size: 13px;
  color: $text-secondary;
}

.suggestions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  justify-content: center;
}

.typing-row {
  display: flex;
  gap: 10px;
  align-items: flex-start;
}

.typing-avatar {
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
}

.typing-bubble {
  display: flex;
  align-items: center;
  gap: 4px;
  padding: 14px;
  border: 1px solid $border-light;
  border-radius: 12px;
  background: $card-bg;

  span {
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: $text-placeholder;
    animation: bounce 1.4s infinite ease-in-out both;

    &:nth-child(1) { animation-delay: -0.32s; }
    &:nth-child(2) { animation-delay: -0.16s; }
  }
}

@keyframes bounce {
  0%, 80%, 100% { transform: scale(0.4); opacity: 0.6; }
  40% { transform: scale(1); opacity: 1; }
}

// 窄屏：会话列表收成浮层，点 ☰ 展开，避免把对话区挤成一条。
@media (max-width: 900px) {
  .ai-chat {
    position: relative;
    gap: 0;
  }

  .chat-aside {
    position: absolute;
    top: 0;
    left: 0;
    bottom: 0;
    z-index: 20;
    width: 240px;
    transform: translateX(-105%);
    transition: transform 0.2s ease;
    box-shadow: var(--shadow-lg, 0 6px 20px rgba(139, 69, 19, 0.18));
  }

  .ai-chat.is-panel-open .chat-aside {
    transform: translateX(0);
  }

  .panel-toggle {
    display: inline-flex;
    align-items: center;
    justify-content: center;
  }

  .chat-main {
    padding: 10px 12px 6px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .chat-aside { transition: none; }
  .typing-bubble span { animation: none; }
}
</style>
