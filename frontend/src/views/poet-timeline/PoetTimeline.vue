<!--
  M6 诗人生平时间线（重写版 — 参照 B 站"唐诗群星闪耀时"视频效果）
  负责人：Xuflowers
  风格：沿用 tokens.scss + elegant.scss，不引入星空深蓝
  数据：现有 Poet (birth_year/death_year) + PoetEvent
  效果：每条线 = 诗人一生（出生→去世），右端点 = 星点，点击看详情
-->
<template>
  <div class="page poet-timeline-page">
    <h2 class="page-title">📜 唐诗群星 · 诗人生平时间线</h2>
    <p class="page-sub">每条线 = 一位诗人的一生；右端点 = 诗人化作的那颗星</p>

    <!-- 筛选条 -->
    <div class="filter-bar">
      <el-input
        v-model="keyword"
        placeholder="搜索诗人姓名"
        class="filter-search"
        clearable
        @keyup.enter="loadPoets"
      >
        <template #append><el-button @click="loadPoets">搜索</el-button></template>
      </el-input>
      <el-select v-model="selectedDynasty" placeholder="按朝代" clearable class="filter-dynasty" @change="loadPoets">
        <el-option label="先秦" value="先秦" />
        <el-option label="汉" value="汉" />
        <el-option label="唐" value="唐" />
        <el-option label="宋" value="宋" />
        <el-option label="元" value="元" />
      </el-select>
      <div class="legend">
        <span class="dot live"></span> 在世线
        <span class="dot star"></span> 星点（去世）
      </div>
    </div>

    <!-- SVG 时间线主区 -->
    <el-card class="timeline-card">
      <div v-if="validPoets.length === 0 && !loading" class="empty-wrap">
        <el-empty description="暂无有生卒年的诗人" />
      </div>
      <div v-else class="svg-wrap">
        <svg
          :viewBox="`0 0 ${svgWidth} ${svgHeight}`"
          preserveAspectRatio="xMinYMin meet"
          class="timeline-svg"
        >
          <!-- 顶部年份刻度尺 -->
          <g class="axis-top">
            <line :x1="padLeft" :y1="0" :x2="padLeft" :y2="16" :stroke="T.borderDark" />
            <line v-for="tick in topTicks" :key="tick.year"
              :x1="tick.x" :y1="0" :x2="tick.x" :y2="20"
              :stroke="T.borderLight" stroke-width="1" />
            <text v-for="tick in topTicks" :key="'t'+tick.year"
              :x="tick.x" :y="36"
              class="year-label">{{ tick.year }} AD</text>
          </g>

          <!-- 底部时间轴 -->
          <line
            :x1="padLeft" :y1="axisY"
            :x2="padLeft + plotWidth" :y2="axisY"
            :stroke="T.borderDark" stroke-width="1.5" />

          <!-- 每位诗人的水平线 -->
          <g v-for="(p, idx) in validPoets" :key="p.id" class="poet-line-group"
             :class="{ hover: hoverPoet === p.id, active: currentPoet && currentPoet.id === p.id }"
             @mouseenter="hoverPoet = p.id" @mouseleave="hoverPoet = null"
             @click="selectPoet(p.id)"
             style="cursor: pointer;">
            <!-- 诗名标签（线左侧）-->
            <text
              :x="padLeft - 8" :y="rowY(idx) + 4"
              class="poet-label"
              text-anchor="end"
            >{{ p.name }}
              <tspan class="poet-years">  {{ p.birth_year }}–{{ p.death_year }}</tspan>
            </text>

            <!-- 出生年竖线 -->
            <line :x1="yearToX(p.birth_year)" :y1="rowY(idx) - 6"
                  :x2="yearToX(p.birth_year)" :y2="rowY(idx) + 6"
                  :stroke="T.primary" stroke-width="2" />
            <!-- 去世年竖线 -->
            <line :x1="yearToX(p.death_year)" :y1="rowY(idx) - 6"
                  :x2="yearToX(p.death_year)" :y2="rowY(idx) + 6"
                  :stroke="T.danger" stroke-width="2" />

            <!-- 在世水平线（核心）-->
            <line
              :x1="yearToX(p.birth_year)" :y1="rowY(idx)"
              :x2="yearToX(p.death_year)" :y2="rowY(idx)"
              :stroke="T.primary"
              :stroke-width="hoverPoet === p.id || (currentPoet && currentPoet.id === p.id) ? 4 : 2.5"
              :opacity="hoverPoet && hoverPoet !== p.id && !(currentPoet && currentPoet.id === p.id) ? 0.3 : 1"
              stroke-linecap="round"
              class="life-line" />

            <!-- 星点（去世端）-->
            <g :transform="`translate(${yearToX(p.death_year)}, ${rowY(idx)})`">
              <!-- 星晕（浅底圆）-->
              <circle r="8" :fill="T.primaryBg" :opacity="hoverPoet === p.id ? 1 : 0.5" />
              <!-- 星点核心（朱砂红实心）-->
              <circle r="3.5" :fill="T.danger" />
              <!-- 十字光芒 -->
              <line x1="-6" y1="0" x2="-9" y2="0" :stroke="T.danger" stroke-width="1" opacity="0.7" />
              <line x1="6"  y1="0" x2="9"  y2="0" :stroke="T.danger" stroke-width="1" opacity="0.7" />
              <line x1="0" y1="-6" x2="0" y2="-9" :stroke="T.danger" stroke-width="1" opacity="0.7" />
              <line x1="0" y1="6"  x2="0" y2="9"  :stroke="T.danger" stroke-width="1" opacity="0.7" />
            </g>

            <!-- PoetEvent 事件点（在线上打点，松绿）-->
            <g v-for="ev in (poetEvents[p.id] || [])" :key="ev.id">
              <circle
                :cx="yearToX(ev.year)" :cy="rowY(idx)"
                r="3" :fill="T.success" stroke="#fff" stroke-width="0.5"
                class="event-dot"
                :title="`${ev.year}: ${ev.title}`" />
            </g>
          </g>

          <!-- tooltip -->
          <g v-if="hoverPoet" class="tooltip">
            <rect :x="tooltipX" :y="tooltipY - 22" width="160" height="20" rx="4"
                  :fill="T.textPrimary" opacity="0.92" />
            <text :x="tooltipX + 8" :y="tooltipY - 8" class="tooltip-text">{{ hoverPoetName }}</text>
          </g>
        </svg>
      </div>
    </el-card>

    <!-- 底部：选中诗人详情 -->
    <el-card v-if="currentPoet && currentPoet.events && currentPoet.events.length" class="detail-card">
      <template #header>
        <div class="detail-header">
          <span class="dd-name">{{ currentPoet.name }}</span>
          <span class="dd-meta">
            {{ currentPoet.dynasty }} ·
            {{ currentPoet.birth_year }}–{{ currentPoet.death_year }}
            <span class="dd-count">· 生平 {{ currentPoet.events.length }} 件</span>
          </span>
        </div>
      </template>
      <p v-if="currentPoet.bio" class="poet-bio-full">{{ currentPoet.bio }}</p>
      <el-timeline>
        <el-timeline-item
          v-for="ev in currentPoet.events"
          :key="ev.id"
          :timestamp="ev.year + ' 年'"
          placement="top"
        >
          <div class="timeline-event">
            <div class="ev-title">{{ ev.title }}</div>
            <div v-if="ev.description" class="ev-desc">{{ ev.description }}</div>
          </div>
        </el-timeline-item>
      </el-timeline>
    </el-card>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import request from '@/api/request'

// ---- JS 版 Design Tokens（与 tokens.scss 保持同步）----
// Vue template 的 :stroke / :fill 只认 JS 变量，不认 SCSS $variable
const T = {
  primary:      '#8b4513',  // 赭石棕
  primaryBg:    '#f3ebe0',
  danger:       '#8b1a1a',  // 朱砂红
  success:      '#226b3b',  // 松绿
  borderLight:  '#f0e8db',
  borderDark:   '#d4c4ac',
  textPrimary:  '#4a3a24',
}

const poets = ref([])
const currentPoet = ref(null)
const keyword = ref('')
const selectedDynasty = ref('')
const loading = ref(false)
const hoverPoet = ref(null)
// 缓存每位诗人的 events（详情接口已 prefetch_related events）
const poetEvents = ref({})

// ---- 筛选掉没有生卒年的诗人（画不了线）----
const validPoets = computed(() =>
  poets.value.filter(p => p.birth_year && p.death_year)
             .sort((a, b) => a.birth_year - b.birth_year)
)

// ---- SVG 布局参数 ----
const padLeft = 120     // 左侧诗名标签宽度
const padRight = 40
const padTop = 48       // 顶部刻度尺高度
const rowHeight = 48    // 每行间距
const axisY = computed(() => padTop + validPoets.value.length * rowHeight + 16)
const plotWidth = 900   // 绘图区宽度
const svgWidth = padLeft + plotWidth + padRight
const svgHeight = computed(() => axisY.value + 32)

// ---- 年份范围 ----
const yearMin = computed(() => {
  const ys = validPoets.value.flatMap(p => [p.birth_year, p.death_year])
  return ys.length ? Math.min(...ys) - 10 : 600
})
const yearMax = computed(() => {
  const ys = validPoets.value.flatMap(p => [p.birth_year, p.death_year])
  return ys.length ? Math.max(...ys) + 10 : 900
})
const yearSpan = computed(() => yearMax.value - yearMin.value || 1)

// ---- 顶部刻度尺（每 50 年一格）----
const topTicks = computed(() => {
  const start = Math.ceil(yearMin.value / 50) * 50
  const ticks = []
  for (let y = start; y <= yearMax.value; y += 50) {
    ticks.push({ year: y, x: yearToX(y) })
  }
  return ticks
})

// ---- 坐标转换 ----
function yearToX(year) {
  return padLeft + ((year - yearMin.value) / yearSpan.value) * plotWidth
}
function rowY(idx) {
  return padTop + idx * rowHeight + rowHeight / 2
}

// ---- Hover tooltip ----
const hoverPoetName = computed(() => {
  const p = validPoets.value.find(x => x.id === hoverPoet.value)
  return p ? `${p.name} (${p.dynasty})` : ''
})
const tooltipX = computed(() => {
  if (!hoverPoet.value) return 0
  const idx = validPoets.value.findIndex(x => x.id === hoverPoet.value)
  const x = yearToX(validPoets.value[idx].death_year)
  return Math.min(x + 8, svgWidth - 170)
})
const tooltipY = computed(() => {
  if (!hoverPoet.value) return 0
  const idx = validPoets.value.findIndex(x => x.id === hoverPoet.value)
  return rowY(idx)
})

// ---- 数据加载 ----
async function loadPoets() {
  loading.value = true
  const params = { page: 1, page_size: 100 }
  if (keyword.value) params.keyword = keyword.value
  if (selectedDynasty.value) params.dynasty = selectedDynasty.value
  try {
    const data = await request.get('/poets/', { params })
    poets.value = data.list || []
    // 预拉取每位诗人的 events（批量，一个接口调用）
    poetEvents.value = {}
    for (const p of poets.value) {
      try {
        const detail = await request.get(`/poets/${p.id}/`)
        if (detail.events) poetEvents.value[p.id] = detail.events
      } catch (e) {}
    }
  } finally {
    loading.value = false
  }
}

async function selectPoet(id) {
  currentPoet.value = await request.get(`/poets/${id}/`)
}

onMounted(loadPoets)
</script>

<!-- 全部颜色/字体引用 tokens，规约 §2.3 禁止硬编码 -->
<style lang="scss" scoped>
.page { max-width: 1280px; margin: 0 auto; padding: 24px 16px; }

.page-title {
  font-family: $font-song;
  font-size: 22px;
  font-weight: 700;
  color: $primary-deep;
  margin-bottom: 4px;
}
.page-sub {
  font-size: 13px;
  color: $text-secondary;
  margin-bottom: 16px;
}

// ---- 筛选条 ----
.filter-bar {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 16px;
  .filter-search { width: 320px; }
  .filter-dynasty { width: 130px; }
  .legend {
    margin-left: auto;
    display: flex;
    align-items: center;
    gap: 12px;
    font-size: 12px;
    color: $text-secondary;
    .dot {
      display: inline-block; width: 12px; height: 2px;
      &.live { background: $primary; }
      &.star { background: $danger; }
    }
  }
}

// ---- SVG 容器：宽度自适应 ----
.timeline-card {
  :deep(.el-card__body) { padding: 0; overflow-x: auto; }
}
.svg-wrap {
  width: 100%;
  overflow-x: auto;
  padding: 0 0 8px;
}
.timeline-svg {
  width: 100%;
  max-width: 1240px;
  display: block;
  cursor: pointer;
}

// ---- 年份标注 ----
.year-label {
  font-family: $font-ui;
  font-size: 11px;
  fill: $text-secondary;
  text-anchor: middle;
}

// ---- 诗名标签 ----
.poet-label {
  font-family: $font-song;
  font-size: 14px;
  font-weight: 700;
  fill: $text-primary;
  :deep(tspan) {
    font-family: $font-ui;
    font-size: 11px;
    font-weight: 400;
    fill: $text-secondary;
  }
}

// ---- 交互态 ----
.poet-line-group {
  .life-line {
    transition: stroke-width $ease, opacity $ease;
  }
  &.hover .poet-label, &.active .poet-label {
    fill: $primary-deep;
    font-weight: 800;
  }
}

// ---- 事件点 ----
.event-dot {
  cursor: pointer;
  transition: r $ease;
  &:hover { r: 5; }
}

// ---- tooltip ----
.tooltip-text {
  font-family: $font-ui;
  font-size: 12px;
  fill: #fff;
  dominant-baseline: middle;
}

// ---- 详情卡 ----
.detail-card { margin-top: 16px; }
.detail-header {
  display: flex; align-items: baseline; gap: 10px;
  .dd-name { font-family: $font-song; font-size: 18px; font-weight: 700; color: $primary-deep; }
  .dd-meta { font-size: 13px; color: $text-regular; }
  .dd-count { color: $primary; margin-left: 4px; }
}
.poet-bio-full {
  font-size: 14px; color: $text-regular; line-height: 1.8;
  margin: 12px 0 20px; padding: 12px 16px;
  background: $page-bg; border-radius: $radius-base;
  border-left: 3px solid $primary-light;
}
.timeline-event {
  padding: 10px 14px; background: $primary-bg;
  border-radius: $radius-base; border-left: 3px solid $success;
  .ev-title { font-size: 14px; font-weight: 600; color: $primary-deep; margin-bottom: 4px; }
  .ev-desc { font-size: 12px; color: $text-secondary; line-height: 1.7; }
}
.empty-wrap { padding: 16px 0; }
</style>
