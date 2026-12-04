<!--
  M3 闯关 —— 答题页（票 #25）
  负责人：willow-yo
  规约：docs/渲染风格规约.md
    §6.4 单题卡片、居中最大宽度 680px
    §6.4 答题状态不加 hover 上浮（考试状态不应有浮动）
    §6.4 选项白底圆角，选中态赭石描边 + 浅赭底
    §2.3 / §9.4 颜色一律引用主题令牌，不硬编码色值
  说明：本票只做出题与作答交互，提交判分在 #26 实现。
-->
<template>
  <div class="page challenge-play-page">
    <!-- 关卡信息条 -->
    <header class="level-bar">
      <el-button link @click="goBack">← 返回关卡</el-button>
      <span class="level-title">{{ level.name }}</span>
      <div class="bar-right">
        <span class="bar-item">进度 {{ currentIndex + 1 }} / {{ questions.length }}</span>
        <span class="bar-item">历史最高 {{ level.best_score }}</span>
      </div>
    </header>

    <el-card v-if="failed" class="state-card">
      <el-empty description="关卡不存在或题库数据不足，无法出题" />
      <div class="state-actions">
        <el-button @click="goBack">返回关卡列表</el-button>
      </div>
    </el-card>

    <el-card v-else v-loading="loading" class="question-card">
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
            :disabled="currentIndex === questions.length - 1"
            @click="nextQuestion"
          >下一题</el-button>
        </div>
      </template>
    </el-card>

    <!-- 题号导航 -->
    <div v-if="!failed && questions.length" class="question-nav">
      <span
        v-for="(question, index) in questions"
        :key="question.question_id"
        class="nav-dot"
        :class="{ 'is-current': index === currentIndex, 'is-answered': isAnswered(question) }"
        @click="currentIndex = index"
      >{{ index + 1 }}</span>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { fetchLevel } from '@/api/challenge'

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

    const state = {}
    for (const question of questions.value) {
      if (question.type === 'arrange') {
        state[question.question_id] = { chosen: [] }
      }
    }
    arrangeState.value = state
  } catch (error) {
    // 错误提示由 request.js 拦截器统一弹出，这里只切到失败态
    failed.value = true
    questions.value = []
  } finally {
    loading.value = false
  }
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

function goBack() {
  router.push('/challenge')
}

onMounted(load)
</script>

<style lang="scss" scoped>
.page {
  max-width: 680px;
  margin: 0 auto;
  padding: $spacing-xl $spacing-base;
}

// ---- 关卡信息条 ----
.level-bar {
  display: flex;
  align-items: center;
  gap: $spacing-md;
  padding: $spacing-md 0;
  margin-bottom: $spacing-base;
  border-bottom: 1px solid $border-light;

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
.question-card,
.state-card {
  :deep(.el-card__body) {
    padding: $spacing-xl;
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
</style>
