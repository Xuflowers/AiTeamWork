<!--
  M3 闯关 —— 答题页与结果页（票 #25 出题作答 + 票 #26 提交判分）
  负责人：willow-yo
  规约：docs/渲染风格规约.md
    §6.4 单题卡片、居中最大宽度 680px
    §6.4 答题状态不加 hover 上浮（考试状态不应有浮动）
    §6.4 选项白底圆角，选中态赭石描边 + 浅赭底
    §2.3 / §9.4 颜色一律引用主题令牌，不硬编码色值
-->
<template>
  <div class="page challenge-play-page">
    <!-- 关卡信息条 -->
    <header class="level-bar">
      <el-button link @click="goBack">← 返回关卡</el-button>
      <span class="level-title">{{ level.name }}</span>
      <div class="bar-right">
        <template v-if="!result">
          <span class="bar-item">进度 {{ currentIndex + 1 }} / {{ questions.length }}</span>
          <span class="bar-item">历史最高 {{ level.best_score }}</span>
        </template>
      </div>
    </header>

    <!-- 关卡不存在 / 题库不足 -->
    <el-card v-if="failed" class="state-card">
      <el-empty description="关卡不存在或题库数据不足，无法出题" />
      <div class="state-actions">
        <el-button @click="goBack">返回关卡列表</el-button>
      </div>
    </el-card>

    <!-- 结果页 -->
    <el-card v-else-if="result" class="result-card">
      <template #header>
        <div class="result-head-header">
          <span>闯关结果</span>
        </div>
      </template>

      <div class="result-head" :class="result.passed ? 'is-pass' : 'is-fail'">
        <span class="result-score">{{ result.score }}</span>
        <div class="result-meta">
          <p class="result-verdict">{{ result.passed ? '🎉 恭喜通关' : '继续努力' }}</p>
          <p class="result-sub">
            答对 {{ result.correct_count }} / {{ result.details.length }} 题 ·
            通关线 {{ result.pass_score }} 分 ·
            历史最高 {{ result.best_score }} 分
          </p>
          <p v-if="result.best_updated" class="result-tip">已刷新你的最高分</p>
        </div>
      </div>

      <div class="detail-scroll">
        <div class="detail-list">
          <div
            v-for="(detail, index) in result.details"
            :key="detail.question_id"
            class="detail-item"
            :class="detail.correct ? 'is-correct' : 'is-wrong'"
          >
            <div class="detail-head">
              <span class="detail-index">第 {{ index + 1 }} 题 · {{ detail.type_label }}</span>
              <el-tag :type="detail.correct ? 'success' : 'danger'" size="small" effect="plain">
                {{ detail.correct ? `答对 +${detail.points}` : '答错 +0' }}
              </el-tag>
            </div>

            <p class="detail-stem">{{ detail.stem }}</p>
            <p class="detail-line">
              你的答案：<strong>{{ formatAnswer(detail.your_answer) || '未作答' }}</strong>
            </p>
            <p v-if="!detail.correct" class="detail-line">
              正确答案：<strong class="text-ok">{{ formatAnswer(detail.correct_answer) }}</strong>
            </p>
            <p class="detail-analysis">解析：{{ detail.analysis }}</p>

            <!-- v1.5 T2.6：答错的题可让 AI 进一步讲解 -->
            <div v-if="!detail.correct" class="explain-area">
              <el-button
                type="primary"
                plain
                size="small"
                :loading="explainLoadingId === detail.question_id"
                @click="askAiExplain(detail)"
              >
                🤖 AI 讲解这道题
              </el-button>
            </div>
          </div>
        </div>
      </div>

      <div class="result-footer">
        <el-button @click="goBack">返回关卡列表</el-button>
        <el-button type="primary" @click="retry">再闯一次</el-button>
      </div>

      <!-- v1.5 T2.6：AI 讲解弹窗（destroy-on-close 保证关闭后清理内容） -->
      <el-dialog
        v-model="explainVisible"
        title="🤖 AI 讲解"
        width="560px"
        destroy-on-close
        @closed="resetExplain"
      >
        <div v-loading="explainLoading" class="ai-explain-content">
          <p v-if="explainError" class="explain-error">{{ explainError }}</p>
          <template v-else>
            <div class="explain-poem">
              <strong>{{ explainContext.stem }}</strong>
              <span class="explain-poem-meta">{{ explainContext.typeLabel }}</span>
            </div>
            <div v-if="explainCached" class="explain-cached">
              已命中缓存，未重复调用 AI
            </div>
            <div class="explain-body">{{ explainText }}</div>
            <div v-if="explainModel" class="explain-meta">— 由 {{ explainModel }} 生成</div>
          </template>
        </div>
        <template #footer>
          <el-button @click="explainVisible = false">我知道了</el-button>
        </template>
      </el-dialog>
    </el-card>

    <!-- 答题页 -->
    <template v-else>
      <el-card v-loading="loading" class="question-card">
        <template v-if="currentQuestion">
          <div class="question-head">
            <el-tag size="small" effect="plain">{{ currentQuestion.type_label }}</el-tag>
            <span class="q-index">第 {{ currentIndex + 1 }} 题</span>
          </div>

          <p class="question-stem">{{ currentQuestion.stem }}</p>

          <!-- 选择题 -->
          <div v-if="currentQuestion.type === 'choice'" class="option-list">
            <div
              v-for="(option, index) in currentQuestion.options"
              :key="index"
              class="option-item"
              :class="{ 'is-selected': answers[currentQuestion.question_id] === LETTERS[index] }"
              @click="setAnswer(LETTERS[index])"
            >
              <span class="option-letter">{{ LETTERS[index] }}</span>
              <span class="option-text">{{ option }}</span>
            </div>
          </div>

          <!-- 判断题 -->
          <div v-else-if="currentQuestion.type === 'judge'" class="option-list judge-list">
            <div
              v-for="option in JUDGE_OPTIONS"
              :key="option"
              class="option-item"
              :class="{ 'is-selected': answers[currentQuestion.question_id] === option }"
              @click="setAnswer(option)"
            >
              <span class="option-text">{{ option }}</span>
            </div>
          </div>

          <!-- 填空题 -->
          <div v-else-if="currentQuestion.type === 'fill'" class="fill-area">
            <el-input
              :model-value="answers[currentQuestion.question_id] || ''"
              placeholder="请补充空缺部分"
              size="large"
              @update:model-value="setAnswer($event)"
            />
          </div>

          <!-- 匹配题 -->
          <div v-else-if="currentQuestion.type === 'match'" class="match-area">
            <div
              v-for="title in currentQuestion.options.left"
              :key="title"
              class="match-row"
            >
              <span class="match-left">《{{ title }}》</span>
              <el-select
                :model-value="matchValue(title)"
                placeholder="选择作者"
                class="match-select"
                @update:model-value="setMatch(title, $event)"
              >
                <el-option
                  v-for="author in currentQuestion.options.right"
                  :key="author"
                  :label="author"
                  :value="author"
                />
              </el-select>
            </div>
          </div>

          <!-- 排序题 -->
          <div v-else-if="currentQuestion.type === 'arrange'" class="arrange-area">
            <p class="hint">按正确顺序点击诗句（点击已选项可移除）</p>
            <div class="arrange-chosen">
              <el-tag
                v-for="(line, index) in arrangeChosen"
                :key="line"
                closable
                class="chosen-tag"
                @close="removeArranged(index)"
              >{{ index + 1 }}. {{ line }}</el-tag>
            </div>
            <div class="arrange-pool">
              <div
                v-for="line in arrangePool"
                :key="line"
                class="arrange-item"
                @click="pickArranged(line)"
              >{{ line }}</div>
            </div>
          </div>

          <!-- 底部导航 -->
          <div class="card-footer">
            <el-button :disabled="currentIndex === 0" @click="prevQuestion">上一题</el-button>
            <el-button
              v-if="currentIndex < questions.length - 1"
              @click="nextQuestion"
            >下一题</el-button>
            <el-button
              v-else
              type="primary"
              :loading="submitting"
              @click="submit"
            >提交</el-button>
          </div>
        </template>
      </el-card>

      <!-- 题号导航 -->
      <div v-if="questions.length" class="question-nav">
        <span
          v-for="(question, index) in questions"
          :key="question.question_id"
          class="nav-dot"
          :class="{ 'is-current': index === currentIndex, 'is-answered': isAnswered(question) }"
          @click="currentIndex = index"
        >{{ index + 1 }}</span>
      </div>
    </template>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { fetchLevel, submitLevel } from '@/api/challenge'
import request from '@/api/request'

const LETTERS = ['A', 'B', 'C', 'D']
const JUDGE_OPTIONS = ['对', '错']

const route = useRoute()
const router = useRouter()

const level = ref({ name: '', best_score: 0 })
const questions = ref([])
const answers = ref({})
const arrangeState = ref({})
const currentIndex = ref(0)
const loading = ref(false)
const failed = ref(false)
const submitting = ref(false)
const result = ref(null)

// ---- v1.5 T2.6 AI 讲解状态 ----
const explainVisible = ref(false)
const explainLoading = ref(false)
const explainLoadingId = ref('')
const explainText = ref('')
const explainModel = ref('')
const explainCached = ref(false)
const explainError = ref('')
const explainContext = ref({ stem: '', typeLabel: '' })

const levelIndex = computed(() => Number(route.params.levelIndex))

const currentQuestion = computed(() => questions.value[currentIndex.value] || {})

const arrangeChosen = computed(() => {
  const state = arrangeState.value[currentQuestion.value.question_id]
  return state ? state.chosen : []
})

const arrangePool = computed(() => {
  const all = currentQuestion.value.options?.items || []
  const chosen = arrangeChosen.value
  return all.filter((line) => !chosen.includes(line))
})

async function load() {
  loading.value = true
  failed.value = false
  try {
    const data = await fetchLevel(levelIndex.value)
    questions.value = data.questions || []
    level.value = {
      name: data.name || `第 ${levelIndex.value + 1} 关`,
      best_score: data.best_score ?? 0,
    }
    resetArrangeState()
  } catch (error) {
    // 错误提示由 request.js 拦截器统一弹出，这里只切到失败态
    failed.value = true
    questions.value = []
  } finally {
    loading.value = false
  }
}

function resetArrangeState() {
  const state = {}
  for (const question of questions.value) {
    if (question.type === 'arrange') {
      state[question.question_id] = { chosen: [] }
    }
  }
  arrangeState.value = state
}

function setAnswer(value) {
  answers.value = { ...answers.value, [currentQuestion.value.question_id]: value }
}

function matchValue(title) {
  const current = answers.value[currentQuestion.value.question_id]
  return current && typeof current === 'object' ? current[title] : undefined
}

function setMatch(title, author) {
  const questionId = currentQuestion.value.question_id
  const previous = answers.value[questionId]
  const current = previous && typeof previous === 'object' ? { ...previous } : {}
  current[title] = author
  answers.value = { ...answers.value, [questionId]: current }
}

function pickArranged(line) {
  const questionId = currentQuestion.value.question_id
  const state = arrangeState.value[questionId] || { chosen: [] }
  const chosen = [...state.chosen, line]
  arrangeState.value = { ...arrangeState.value, [questionId]: { chosen } }
  answers.value = { ...answers.value, [questionId]: chosen }
}

function removeArranged(index) {
  const questionId = currentQuestion.value.question_id
  const state = arrangeState.value[questionId] || { chosen: [] }
  const chosen = state.chosen.filter((_, position) => position !== index)
  arrangeState.value = { ...arrangeState.value, [questionId]: { chosen } }
  answers.value = { ...answers.value, [questionId]: chosen }
}

function isAnswered(question) {
  const value = answers.value[question.question_id]
  if (value === undefined || value === null || value === '') return false

  // 匹配题：必须每一首诗词都选了作者，只填一部分不算完成
  if (question.type === 'match') {
    const left = question.options?.left || []
    if (!left.length) return false
    return left.every((title) => {
      const picked = value[title]
      return picked !== undefined && picked !== null && picked !== ''
    })
  }

  // 排序题：必须把所有句子都排进去
  if (question.type === 'arrange') {
    if (!Array.isArray(value)) return false
    const total = question.options?.items?.length || 0
    return value.length === total && total > 0
  }

  if (Array.isArray(value)) return value.length > 0
  if (typeof value === 'object') return Object.keys(value).length > 0
  return true
}

function prevQuestion() {
  if (currentIndex.value > 0) currentIndex.value -= 1
}

function nextQuestion() {
  if (currentIndex.value < questions.value.length - 1) currentIndex.value += 1
}

async function submit() {
  const unanswered = questions.value.filter((question) => !isAnswered(question))
  if (unanswered.length > 0) {
    ElMessage.warning(`还有 ${unanswered.length} 题未作答，请先完成`)
    return
  }

  submitting.value = true
  try {
    const payload = questions.value.map((question) => ({
      question_id: question.question_id,
      answer: answers.value[question.question_id],
    }))
    result.value = await submitLevel(levelIndex.value, payload)
    level.value = { ...level.value, best_score: result.value.best_score }
  } catch (error) {
    // 错误提示由 request.js 的响应拦截器统一弹出，这里保证异常不外泄，
    // 用户停留在答题页可重新提交。
  } finally {
    submitting.value = false
  }
}

// v1.5 T2.6 — 调 #26 AI 讲解接口，为单道错题生成讲解
async function askAiExplain(detail) {
  if (!detail?.poem_id) {
    ElMessage.warning('这道题缺少诗词信息，无法生成讲解')
    return
  }

  explainContext.value = {
    stem: detail.stem,
    typeLabel: detail.type_label,
  }
  explainText.value = ''
  explainModel.value = ''
  explainCached.value = false
  explainError.value = ''
  explainLoadingId.value = detail.question_id
  explainLoading.value = true
  explainVisible.value = true

  try {
    // 单独设 timeout 25s：后端 AI_TIMEOUT=20s，大模型调用可能超过前端默认 10s，
    // 不覆盖会出现「后端还在算、前端已超时」的假失败（见 issue #53 第 1 条）。
    // 路径不带 /ai 前缀，实际挂载在 /api/v1/ 下（组长在 issue #58 裁定）。
    const data = await request.post(
      '/explain',
      {
        poem_id: detail.poem_id,
        question_type: detail.type,
        your_answer: formatAnswer(detail.your_answer),
      },
      { timeout: 25000 },
    )
    explainText.value = data.explanation
    explainModel.value = data.model
    explainCached.value = !!data.cached
  } catch (error) {
    // request 拦截器已弹过提示（AI 不可用时弹「AI 助手暂不可用」），
    // 这里只把弹窗内容切成错误态，不重复弹 toast。
    explainError.value = 'AI 讲解暂时不可用，请稍后再试'
  } finally {
    explainLoading.value = false
    explainLoadingId.value = ''
  }
}

// 弹窗关闭后清理，避免下次打开闪出上一次的内容
function resetExplain() {
  explainText.value = ''
  explainModel.value = ''
  explainCached.value = false
  explainError.value = ''
  explainContext.value = { stem: '', typeLabel: '' }
}

function retry() {
  result.value = null
  answers.value = {}
  currentIndex.value = 0
  resetArrangeState()
  load()
}

function goBack() {
  router.push('/challenge')
}

function formatAnswer(value) {
  if (value === undefined || value === null || value === '') return ''
  if (Array.isArray(value)) return value.join(' / ')
  if (typeof value === 'object') {
    return Object.entries(value)
      .map(([key, author]) => `《${key}》→ ${author}`)
      .join('；')
  }
  return String(value)
}

onMounted(load)
</script>

<style lang="scss" scoped>
.page {
  max-width: 680px;
  margin: 0 auto;
  padding: 0;             // el-main 已统一 padding
  height: 100%;           // 撑满 el-main（骨架层已锁死高度）
  overflow: hidden;       // 页面级禁滚动
  display: flex;
  flex-direction: column;
}

// ---- 关卡信息条 ----
.level-bar {
  display: flex;
  align-items: center;
  gap: $spacing-md;
  padding: $spacing-md 0;
  margin-bottom: $spacing-base;
  border-bottom: 1px solid $border-light;
  flex-shrink: 0;        // 信息条不收缩

  .level-title {
    font-family: $font-song;
    font-size: 16px;
    color: $text-primary;
    font-weight: 600;
  }

  .bar-right {
    margin-left: auto;
    display: flex;
    gap: $spacing-base;
  }

  .bar-item {
    font-size: 12px;
    color: $text-secondary;
  }
}

// ---- 题卡（§6.4 考试状态不加 hover 上浮）----
// 关键：flex 子元素必须 height:0 + flex:1 + min-height:0 三件套
// 才能让内容被容器约束，内部 overflow 生效
.question-card,
.state-card,
.result-card {
  flex: 1;
  height: 0;             // ← 强制从 flex 容器拿高度，不靠内容撑开
  min-height: 0;
  display: flex;
  flex-direction: column;
  :deep(.el-card__body) {
    flex: 1;
    height: 0;            // ← 同样对 body 生效
    min-height: 0;
    display: flex;
    flex-direction: column;
    padding: $spacing-xl;
    overflow: hidden;
  }
}

// 答题页：题卡内容撑满，底部导航固定
.question-card {
  :deep(.el-card__body) {
    overflow-y: auto;    // 答题页题目多时也能内部滚
  }
}

.result-card {
  :deep(.el-card__header) {
    flex-shrink: 0;
    padding: 10px 20px;
    .result-head-header {
      font-family: $font-song;
      font-size: 15px;
      font-weight: 700;
      color: $text-primary;
    }
  }
}

.state-card {
  text-align: center;

  .state-actions {
    margin-top: $spacing-base;
  }
}

.question-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: $spacing-md;

  .q-index {
    font-size: 12px;
    color: $text-secondary;
  }
}

.question-stem {
  font-family: $font-kai;
  font-size: 17px;
  line-height: 1.9;
  color: $text-primary;
  margin: 0 0 $spacing-lg;
}

// ---- 选项（白底圆角；选中态赭石描边 + 浅赭底）----
.option-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.option-item {
  display: flex;
  align-items: center;
  gap: $spacing-md;
  padding: $spacing-md $spacing-base;
  background: $card-bg;
  border: 1px solid $border-basic;
  border-radius: $radius-base;
  cursor: pointer;
  transition: border-color $ease, background $ease;

  &:hover {
    background: $hover-bg;
  }

  &.is-selected {
    border-color: $primary;
    background: $primary-bg;

    .option-letter {
      background: $primary;
      color: $card-bg;
    }
  }

  .option-letter {
    width: 22px;
    height: 22px;
    line-height: 22px;
    text-align: center;
    border-radius: 50%;
    background: $border-light;
    font-size: 12px;
    color: $text-regular;
    flex-shrink: 0;
  }

  .option-text {
    font-family: $font-kai;
    font-size: 15px;
    color: $text-primary;
  }
}

.judge-list {
  flex-direction: row;

  .option-item {
    flex: 1;
    justify-content: center;
  }
}

.fill-area {
  padding-top: $spacing-sm;
}

// ---- 匹配题 ----
.match-area {
  display: flex;
  flex-direction: column;
  gap: $spacing-md;
}

.match-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: $spacing-base;
  padding: 10px 14px;
  background: $sidebar-bg;
  border-radius: $radius-base;

  .match-left {
    font-family: $font-kai;
    font-size: 15px;
    color: $text-primary;
  }

  .match-select {
    width: 160px;
  }
}

// ---- 排序题 ----
.arrange-area {
  .hint {
    font-size: 12px;
    color: $text-secondary;
    margin: 0 0 10px;
  }
}

.arrange-chosen {
  display: flex;
  flex-direction: column;
  gap: $spacing-sm;
  margin-bottom: $spacing-md;
  min-height: 28px;

  .chosen-tag {
    font-family: $font-kai;
    font-size: 14px;
  }
}

.arrange-pool {
  display: flex;
  flex-direction: column;
  gap: $spacing-sm;
}

.arrange-item {
  padding: 10px 14px;
  background: $card-bg;
  border: 1px dashed $border-dark;
  border-radius: $radius-base;
  font-family: $font-kai;
  font-size: 14px;
  color: $text-primary;
  cursor: pointer;

  &:hover {
    background: $hover-bg;
    border-color: $primary;
  }
}

// ---- 底部导航 ----
.card-footer {
  display: flex;
  justify-content: space-between;
  margin-top: $spacing-xl;
  padding-top: $spacing-base;
  border-top: 1px solid $border-light;
}

// ---- 题号导航 ----
.question-nav {
  display: flex;
  justify-content: center;
  gap: 10px;
  margin-top: $spacing-lg;
}

.nav-dot {
  width: 28px;
  height: 28px;
  line-height: 28px;
  text-align: center;
  border-radius: 50%;
  border: 1px solid $border-basic;
  font-size: 12px;
  color: $text-regular;
  cursor: pointer;

  &.is-answered {
    background: $primary-bg;
    border-color: $primary;
    color: $primary;
  }

  &.is-current {
    background: $primary;
    border-color: $primary;
    color: $card-bg;
  }
}

// ---- 结果页 ----
.result-head {
  flex-shrink: 0;        // 结果头不被挤压
  display: flex;
  align-items: center;
  gap: $spacing-lg;
  padding: $spacing-lg;
  border-radius: $radius-card;
  margin-bottom: $spacing-md;

  &.is-pass {
    background: $primary-bg;
    border-left: 4px solid $success;
  }

  &.is-fail {
    background: $sidebar-bg;
    border-left: 4px solid $danger;
  }

  .result-score {
    font-family: $font-song;
    // §3.2 Data 层级（24px / 700）为统计数字规范；分数是结果页主数字，
    // 按规范取 Data 层级，不使用规范外的 44px。
    font-size: 24px;
    font-weight: 700;
    line-height: 1;
    color: $text-primary;
  }

  .result-meta {
    .result-verdict {
      margin: 0 0 $spacing-xs;
      font-family: $font-song;
      // §3.2 H2 区域标题层级（17px / 700）
      font-size: 17px;
      color: $text-primary;
    }

    .result-sub {
      margin: 0;
      font-size: 13px;
      color: $text-secondary;
    }

    .result-tip {
      margin: $spacing-xs 0 0;
      font-size: 12px;
      color: $success;
    }
  }
}

.detail-scroll {
  flex: 1;
  min-height: 0;
  overflow-y: auto;      // 错题详情内部滚动
  padding-right: 4px;
}

.detail-list {
  display: flex;
  flex-direction: column;
  gap: $spacing-md;
}

.detail-item {
  padding: $spacing-base;
  border: 1px solid $border-basic;
  border-radius: $radius-base;
  border-left: 3px solid $border-dark;

  &.is-correct {
    border-left-color: $success;
  }

  &.is-wrong {
    border-left-color: $danger;
  }
}

.detail-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: $spacing-sm;

  .detail-index {
    font-size: 12px;
    color: $text-secondary;
  }
}

.detail-stem {
  font-family: $font-kai;
  font-size: 15px;
  color: $text-primary;
  margin: 0 0 $spacing-sm;
  line-height: 1.8;
}

.detail-line {
  margin: 0 0 $spacing-xs;
  font-size: 13px;
  color: $text-regular;

  strong {
    color: $text-primary;
  }

  .text-ok {
    color: $success;
  }
}

.detail-analysis {
  margin: $spacing-sm 0 0;
  font-size: 13px;
  color: $text-secondary;
  line-height: 1.7;
}

.explain-area {
  margin-top: $spacing-md;
}

.ai-explain-content {
  min-height: 80px;
}

.explain-poem {
  padding: $spacing-md $spacing-base;
  background: $sidebar-bg;
  border-radius: $radius-base;
  margin-bottom: $spacing-md;

  strong {
    font-family: $font-kai;
    font-size: 15px;
    color: $text-primary;
  }
}

.explain-poem-meta {
  display: block;
  margin-top: $spacing-xs;
  font-size: 12px;
  color: $text-secondary;
}

.explain-cached {
  margin-bottom: $spacing-sm;
  padding: $spacing-xs $spacing-sm;
  background: $primary-bg;
  border-radius: $radius-base;
  font-size: 12px;
  color: $primary;
}

.explain-body {
  font-family: $font-kai;
  font-size: 15px;
  line-height: 1.9;
  color: $text-primary;
  white-space: pre-wrap;
}

.explain-meta {
  margin-top: $spacing-md;
  font-size: 12px;
  color: $text-secondary;
}

.explain-error {
  margin: 0;
  padding: $spacing-base;
  background: $sidebar-bg;
  border-left: 3px solid $danger;
  border-radius: $radius-base;
  font-size: 14px;
  color: $text-regular;
}

.result-footer {
  flex-shrink: 0;        // 底部按钮固定
  display: flex;
  justify-content: flex-end;
  gap: $spacing-md;
  margin-top: $spacing-md;
  padding-top: $spacing-base;
  border-top: 1px solid $border-light;
}
</style>
