<!--
  M4 复习答题页（新增）
  负责人：Xuflowers
  流程：加载到期队列 → 逐首展示 → 用户点「记住了/没记住」→ 上报 → 后端调 mastery 算法 → 汇总
-->
<template>
  <div class="page review-play">
    <!-- 顶部进度条 -->
    <header class="play-header">
      <el-button link @click="backToPlan">← 返回复习计划</el-button>
      <div class="progress-wrap">
        <div class="progress-text">
          第 {{ currentIdx + 1 }} / {{ queue.length }} 首
          <span v-if="sessionStats" class="session-sub">
            · 本次对 {{ sessionStats.right }} 错 {{ sessionStats.wrong }}
          </span>
        </div>
        <el-progress
          :percentage="Math.round((currentIdx / queue.length) * 100)"
          :stroke-width="10"
          :color="progressColor"
        />
      </div>
    </header>

    <!-- 队列加载中 -->
    <el-card v-if="loading" class="play-card" v-loading="true" />

    <!-- 没有到期的 -->
    <el-card v-else-if="queue.length === 0" class="play-card">
      <el-empty description="🎉 太棒了！今天没有到期的复习项">
        <el-button type="primary" @click="backToPlan">返回复习计划</el-button>
      </el-empty>
    </el-card>

    <!-- 答题中 -->
    <template v-else-if="!finished">
      <el-card class="play-card">
        <template #header>
          <div class="poem-header">
            <span class="poem-index">#{{ currentIdx + 1 }}</span>
            <span class="poem-title">{{ current.poem_title }}</span>
            <span class="poet-dyn">{{ current.poet_name }} · {{ currentPoem?.dynasty }}</span>
            <el-tag class="mastery-tag" :color="masteryColor(current.mastery)" effect="dark">
              掌握度 {{ current.mastery }}
            </el-tag>
          </div>
        </template>

        <!-- 正文：默认隐藏，点一下展开 -->
        <div class="poem-content" :class="{ hidden: !revealed }">
          <p v-for="(line, i) in poemLines" :key="i" class="poem-line">{{ line }}</p>
          <p v-if="currentPoem?.translation" class="poem-extra">
            <strong>译文：</strong>{{ currentPoem.translation }}
          </p>
          <p v-if="currentPoem?.appreciation" class="poem-extra">
            <strong>赏析：</strong>{{ currentPoem.appreciation }}
          </p>
        </div>
        <div v-if="!revealed" class="poem-hidden-hint" @click="revealed = true">
          <el-icon :size="28"><View /></el-icon>
          <p>点击查看正文</p>
        </div>

        <!-- 答题区：答完之前禁止按钮重复点击 -->
        <div class="answer-area">
          <el-button
            size="large"
            type="success"
            :disabled="answered"
            @click="submitAnswer(true)"
          >
            ✔ 我记住了
          </el-button>
          <el-button
            size="large"
            type="danger"
            :disabled="answered"
            @click="submitAnswer(false)"
          >
            ✘ 还没记住
          </el-button>
        </div>

        <!-- 答错后：AI 讲解 + 手动下一首（v1.5 bugfix: 不自动跳下一首，等用户看完讲解）-->
        <div v-if="answered && !lastAnswerCorrect" class="explain-area">
          <el-button
            type="primary"
            plain
            :loading="explainLoading"
            @click="askAiExplain"
          >
            🤖 AI 帮我讲解这首诗
          </el-button>
          <el-button style="margin-left: 8px" @click="next">继续下一首 →</el-button>
          <p class="explain-hint">答错了？让 AI 帮你梳理重点和记忆要点</p>
        </div>

        <!-- AI 讲解弹窗 -->
        <el-dialog v-model="explainVisible" title="🤖 AI 讲解" width="560px" destroy-on-close>
          <div class="ai-explain-content">
            <div class="explain-poem">
              <strong>{{ current.poem_title }}</strong>
              <span class="explain-poem-meta">{{ current.poet_name }} · {{ currentPoem?.dynasty }}</span>
            </div>
            <div class="explain-body">{{ aiExplanation }}</div>
            <div class="explain-meta" v-if="aiExplainModel">— 由 {{ aiExplanationModel }} 生成</div>
          </div>
          <template #footer>
            <el-button @click="explainVisible = false">我知道了</el-button>
          </template>
        </el-dialog>
      </el-card>
    </template>

    <!-- 完成汇总 -->
    <template v-else>
      <el-card class="play-card">
        <el-result icon="success" title="本次复习完成！">
          <template #extra>
            <el-descriptions :column="3" border class="result-desc">
              <el-descriptions-item label="复习首数">{{ queue.length }}</el-descriptions-item>
              <el-descriptions-item label="答对">{{ sessionStats.right }}</el-descriptions-item>
              <el-descriptions-item label="答错">{{ sessionStats.wrong }}</el-descriptions-item>
            </el-descriptions>
            <p class="result-hint" v-if="sessionStats.wrong > 0">
              ❌ {{ sessionStats.wrong }} 首答错，下一次复习时间已自动排到「今天」（0-30 排期区间）。
            </p>
            <p class="result-hint" v-else>
              ✔ 全部答对！掌握度已提升，下次复习时间自动顺延。
            </p>
            <div class="result-actions">
              <el-button type="primary" @click="backToPlan">返回复习计划</el-button>
              <el-button plain @click="restart">再来一轮</el-button>
            </div>
          </template>
        </el-result>
      </el-card>
    </template>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { View } from '@element-plus/icons-vue'
import request from '@/api/request'

const router = useRouter()

// 队列（到期 + mastery 升序，最弱先练）
const queue = ref([])
const queueRefreshed = ref([])  // 记录上报后的最新 mastery（用于汇总展示）
const loading = ref(false)
const currentIdx = ref(0)
const revealed = ref(false)
const answered = ref(false)
const lastAnswerCorrect = ref(null)  // 上一次答题对错（v1.5 T2.5）
const finished = ref(false)
const currentPoem = ref(null)   // 当前诗的详细信息（正文/译文/赏析）

// v1.5 T2.5 AI 讲解相关
const explainVisible = ref(false)
const explainLoading = ref(false)
const aiExplanation = ref('')
const aiExplanationModel = ref('')

// 本次会话统计
const sessionStats = ref({ right: 0, wrong: 0 })

const current = computed(() => queue.value[currentIdx.value] || {})
const progressColor = computed(() => {
  const r = sessionStats.value.right, w = sessionStats.value.wrong
  const total = r + w
  if (total === 0) return '#8b4513'
  return r / total >= 0.7 ? '#2d8b4f' : '#b8860b'
})

function masteryColor(m) {
  if (m <= 30) return '#8b1a1a'
  if (m <= 60) return '#b8860b'
  if (m <= 80) return '#2d8b4f'
  return '#8b4513'
}

// 把正文拆成行，每两行一组（五言/七言）
const poemLines = computed(() => {
  const c = currentPoem.value?.content || ''
  // 统一换行：把「，」「。」「；」后加换行
  const normalized = c
    .replace(/([，。；])/g, '$1\n')
    .split(/\n+/)
    .map(s => s.trim())
    .filter(Boolean)
  return normalized
})

async function loadQueue() {
  loading.value = true
  try {
    // 到期队列，掌握度升序（最弱优先）
    const data = await request.get('/review/', {
      params: { only_due: 'true', sort: 'mastery_asc' },
    })
    queue.value = data || []
    currentIdx.value = 0
    sessionStats.value = { right: 0, wrong: 0 }
    finished.value = false
    answered.value = false
    revealed.value = false
    if (queue.value.length) {
      await loadCurrentPoem()
    }
  } finally {
    loading.value = false
  }
}

async function loadCurrentPoem() {
  const poemId = current.value.poem
  if (!poemId) return
  // 诗库详情接口，带正文/译文/赏析/tags
  const poemData = await request.get(`/poems/${poemId}/`)
  currentPoem.value = poemData
}

async function submitAnswer(isCorrect) {
  if (answered.value) return
  answered.value = true
  lastAnswerCorrect.value = isCorrect   // v1.5 T2.5 记录对错，控制讲解按钮显隐
  sessionStats.value[isCorrect ? 'right' : 'wrong']++

  try {
    // 调后端 record 接口 —— 自动更新 mastery + 排期
    await request.post('/review/record/', {
      poem_id: current.value.poem,
      is_correct: isCorrect,
    })
    ElMessage.success(isCorrect ? '✅ 答对，掌握度 +15' : '❌ 答错，掌握度 -10，今天再复习')
  } catch (e) {
    ElMessage.error('上报失败，请重试')
    answered.value = false
    lastAnswerCorrect.value = null
    return
  }

  // 答对自动下一首；答错停下看 AI 讲解（setTimeout 只在答对时触发）
  if (isCorrect) {
    setTimeout(() => next(), 1500)
  }
}

// v1.5 T2.5 — 调 #26 AI 讲解接口
async function askAiExplain() {
  const poemId = current.value.poem
  if (!poemId) return

  explainLoading.value = true
  try {
    // 复习模式 = 填空式记忆，question_type 选 fill（后端支持 choice/judge/fill/match/arrange）
    // 单独设 timeout 25s（后端 AI_TIMEOUT=20s，大模型调用可能超过前端默认 10s）
    const data = await request.post(
      '/explain',
      { poem_id: poemId, question_type: 'fill', your_answer: '' },
      { timeout: 25000 }
    )
    aiExplanation.value = data.explanation
    aiExplanationModel.value = data.model
    explainVisible.value = true
  } catch (e) {
    // request 拦截器已弹错误提示（AI 不可用时弹"AI 助手暂不可用"）
    // 这里不用再弹一次，静默即可
  } finally {
    explainLoading.value = false
  }
}

function next() {
  if (currentIdx.value + 1 >= queue.value.length) {
    finished.value = true
  } else {
    currentIdx.value++
    revealed.value = false
    answered.value = false
    lastAnswerCorrect.value = null   // v1.5 T2.5 换诗时重置讲解状态
    loadCurrentPoem()
  }
}

function restart() {
  loadQueue()
}

function backToPlan() {
  router.push('/review')
}

onMounted(loadQueue)
</script>

<style lang="scss" scoped>
// 宽度与内边距是答题页特有的（比列表页窄、上下留白也收紧），公共居中骨架来自 .page。
// 用 .page.review-play 双类选择器：覆盖的是全局 .page 里同名属性，靠单类拼书写顺序太脆。
.page.review-play {
  max-width: 800px;
  padding: $spacing-base;
}

// ---- 顶部 ----
.play-header {
  display: flex;
  align-items: center;
  gap: 16px;
  margin-bottom: 12px;

  .progress-wrap {
    flex: 1;
    .progress-text {
      font-size: 13px;
      color: $text-secondary;
      margin-bottom: 4px;
      .session-sub {
        color: $text-regular;
        font-size: 12px;
      }
    }
  }
}

// ---- 诗标题区 ----
.poem-header {
  display: flex;
  align-items: baseline;
  gap: 10px;
  flex-wrap: wrap;
  .poem-index {
    font-size: 12px;
    color: $text-secondary;
    font-family: $font-ui;
  }
  .poem-title {
    font-family: $font-song;
    font-size: 20px;
    font-weight: 700;
    color: $primary-deep;
  }
  .poet-dyn {
    font-size: 13px;
    color: $text-secondary;
  }
  .mastery-tag {
    margin-left: auto;
  }
}

// ---- 正文区 ----
.poem-content {
  padding: 24px 32px;
  background: $page-bg;
  border-radius: $radius-base;
  border-left: 3px solid $primary-light;
  text-align: center;
  transition: opacity 0.25s;

  &.hidden {
    opacity: 0;
    height: 0;
    padding: 0;
    overflow: hidden;
  }
  .poem-line {
    font-family: $font-song;
    font-size: 20px;
    line-height: 2.2;
    color: $text-primary;
    margin: 4px 0;
  }
  .poem-extra {
    font-family: $font-ui;
    font-size: 13px;
    line-height: 1.8;
    color: $text-secondary;
    text-align: left;
    margin-top: 16px;
    padding-top: 12px;
    border-top: 1px dashed $border-light;
    strong { color: $text-regular; }
  }
}

// ---- 点击遮罩 ----
.poem-hidden-hint {
  padding: 40px 0;
  text-align: center;
  color: $primary;
  cursor: pointer;
  border: 2px dashed $border-light;
  border-radius: $radius-base;
  transition: background $ease;
  &:hover { background: $primary-bg; }
  p { margin-top: 8px; font-size: 14px; }
}

// ---- 答题按钮 ----
.answer-area {
  display: flex;
  justify-content: center;
  gap: 24px;
  margin-top: 24px;
  padding-top: 20px;
  border-top: 1px solid $border-light;
  :deep(.el-button) {
    min-width: 140px;
    font-size: 16px;
  }
}

// ---- v1.5 T2.5 AI 讲解 ----
.explain-area {
  margin-top: 16px;
  padding-top: 16px;
  border-top: 1px dashed $border-light;
  text-align: center;

  .explain-hint {
    margin: 8px 0 0;
    font-size: 12px;
    color: $text-secondary;
  }
}

.ai-explain-content {
  .explain-poem {
    display: flex;
    align-items: baseline;
    gap: 10px;
    padding-bottom: 12px;
    margin-bottom: 12px;
    border-bottom: 1px dashed $border-light;
    strong { font-size: 16px; color: $primary-deep; font-family: $font-song; }
    .explain-poem-meta { font-size: 12px; color: $text-secondary; }
  }
  .explain-body {
    font-size: 14px;
    line-height: 1.9;
    color: $text-primary;
    white-space: pre-wrap;
  }
  .explain-meta {
    margin-top: 16px;
    font-size: 12px;
    color: $text-secondary;
    text-align: right;
  }
}

// ---- 汇总 ----
.result-desc { margin: 12px 0; }
.result-hint {
  font-size: 13px;
  color: $text-secondary;
  margin: 8px 0 16px;
}
.result-actions {
  display: flex;
  justify-content: center;
  gap: 12px;
}
</style>
