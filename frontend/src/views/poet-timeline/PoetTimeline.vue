<!--
  M6 诗人生平时间线
  负责人：Xuflowers（我）
  规约：docs/渲染风格规约.md §6.7 页面布局 + §5.7 时间线
-->
<template>
  <!-- 页面整体：禁滚动 + 固定视口高度 -->
  <div class="page poet-timeline-page">
    <h2 class="page-title">📜 诗人生平时间线</h2>

    <!-- 筛选条 -->
    <div class="filter-bar">
      <el-input
        v-model="keyword"
        placeholder="搜索诗人姓名"
        class="filter-search"
        @keyup.enter="loadPoets"
        clearable
      >
        <template #append>
          <el-button @click="loadPoets">搜索</el-button>
        </template>
      </el-input>
      <el-select v-model="selectedDynasty" placeholder="按朝代" clearable class="filter-dynasty" @change="loadPoets">
        <el-option label="先秦" value="先秦" />
        <el-option label="汉" value="汉" />
        <el-option label="唐" value="唐" />
        <el-option label="宋" value="宋" />
        <el-option label="元" value="元" />
        <el-option label="明" value="明" />
        <el-option label="清" value="清" />
      </el-select>
    </div>

    <!-- 两栏：固定高度，不溢出页面 -->
    <el-row :gutter="16" class="content-row">
      <!-- 左侧：诗人列表（固定高度 + 翻页）-->
      <el-col :span="8" class="col-fixed">
        <el-card class="side-card">
          <template #header>
            诗人 · {{ pagination.total }}
          </template>
          <div v-if="poets.length === 0 && !loading" class="empty-wrap">
            <el-empty description="暂无诗人数据" />
          </div>
          <div v-else class="poet-list">
            <div
              v-for="p in poets"
              :key="p.id"
              class="poet-card"
              :class="{ active: currentPoet && currentPoet.id === p.id }"
              @click="selectPoet(p.id)"
            >
              <div class="poet-name">{{ p.name }}</div>
              <div class="poet-meta">
                <span class="dyn">{{ p.dynasty }}</span>
                <span v-if="p.birth_year || p.death_year" class="years">
                  （{{ p.birth_year || '?' }}–{{ p.death_year || '?' }}）
                </span>
              </div>
              <div v-if="p.bio" class="poet-bio">{{ p.bio.slice(0, 30) }}{{ p.bio.length > 30 ? '…' : '' }}</div>
            </div>
          </div>
          <!-- 侧栏翻页（固定底部）-->
          <div v-if="pagination.pages > 1" class="side-pagination">
            <el-pagination
              background
              layout="prev, pager, next"
              :page-size="pagination.page_size"
              :total="pagination.total"
              v-model:current-page="pagination.page"
              @current-change="loadPoets"
              small
            />
          </div>
        </el-card>
      </el-col>

      <!-- 右侧：诗人详情（固定高度 + 内部滚动）-->
      <el-col :span="16" class="col-fixed">
        <el-card v-if="currentPoet" class="detail-card">
          <template #header>
            <div class="poet-detail-header">
              <span class="pd-name">{{ currentPoet.name }}</span>
              <span class="pd-meta">{{ currentPoet.dynasty }}
                <span v-if="currentPoet.birth_year || currentPoet.death_year">· {{ currentPoet.birth_year || '?' }}–{{ currentPoet.death_year || '?' }}</span>
              </span>
            </div>
          </template>

          <div class="detail-scroll">
            <p v-if="currentPoet.bio" class="poet-bio-full">{{ currentPoet.bio }}</p>

            <el-timeline v-if="currentPoet.events && currentPoet.events.length">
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
            <div v-else class="empty-wrap"><el-empty description="暂无生平事件" /></div>
          </div>
        </el-card>
        <el-card v-else class="detail-card">
          <div class="empty-wrap">
            <el-empty description="← 请从左侧选择一位诗人" />
          </div>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import request from '@/api/request'

const poets = ref([])
const currentPoet = ref(null)
const keyword = ref('')
const selectedDynasty = ref('')
const loading = ref(false)

// 侧栏分页状态
const pagination = reactive({
  page: 1,
  page_size: 6,   // 侧栏高度刚好 6 条
  total: 0,
  pages: 0,
})

async function loadPoets() {
  loading.value = true
  const params = {
    page: pagination.page,
    page_size: pagination.page_size,
  }
  if (keyword.value) {
    params.keyword = keyword.value
    pagination.page = 1
  }
  if (selectedDynasty.value) {
    params.dynasty = selectedDynasty.value
    pagination.page = 1
  }
  try {
    const data = await request.get('/poets/', { params })
    poets.value = data.list || []
    pagination.total = data.total || 0
    pagination.pages = data.pages || 0
  } finally {
    loading.value = false
  }
}

async function selectPoet(id) {
  currentPoet.value = await request.get(`/poets/${id}/`)
}

onMounted(loadPoets)
</script>

<!-- 所有颜色/字体引用 tokens（规约 §2.3 禁止硬编码 Element Plus 默认色）-->
<style lang="scss" scoped>
// ---- 页面：禁滚动 + 固定视口 ----
.page {
  max-width: 1200px;
  margin: 0 auto;
  padding: 16px 16px 12px;
  height: calc(100vh - #{$header-height} - 16px);
  overflow: hidden;    // 页面级禁滚动
  display: flex;
  flex-direction: column;
}
.page-title {
  font-family: $font-song;
  font-size: 20px;
  font-weight: 700;
  color: $primary-deep;
  margin-bottom: 10px;
  flex-shrink: 0;
}

// ---- 筛选条 ----
.filter-bar {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 12px;
  flex-shrink: 0;
  .filter-search { width: 320px; }
  .filter-dynasty { width: 130px; }
}

// ---- 两栏：flex-1 撑满剩余高度 ----
.content-row {
  flex: 1;
  min-height: 0;   // 关键：让子元素 flex 高度能正确收缩
  overflow: hidden;
}
.col-fixed {
  height: 100%;
  display: flex;
  flex-direction: column;
}

// ---- 卡片统一：flex 列 + 固定高度 ----
:deep(.el-card),
.side-card,
.detail-card {
  height: 100%;
  display: flex;
  flex-direction: column;
  :deep(.el-card__body) {
    flex: 1;
    display: flex;
    flex-direction: column;
    overflow: hidden;
    padding: 0;
  }
}

// ---- 左侧：侧栏列表 + 固定底部分页 ----
.poet-list {
  flex: 1;
  overflow: hidden;  // 超出的列表项由分页解决
  display: flex;
  flex-direction: column;
}
.side-pagination {
  flex-shrink: 0;
  padding: 10px 8px;
  border-top: 1px solid $border-light;
  display: flex;
  justify-content: center;
}

// ---- 右侧：详情滚动区 ----
.detail-scroll {
  flex: 1;
  overflow-y: auto;
  padding: 8px 16px 12px;
}

// ---- 诗人卡 ----
.poet-card {
  cursor: pointer;
  padding: 10px 12px;
  border-bottom: 1px solid $border-light;
  transition: background $ease;
  &:hover { background: $hover-bg; }
  &.active {
    background: $primary-bg;
    border-left: 3px solid $primary;
    padding-left: 9px;
  }
  .poet-name {
    font-family: $font-song;
    font-size: 16px;
    font-weight: 700;
    color: $text-primary;
  }
  .poet-meta {
    font-size: 12px;
    color: $text-secondary;
    margin: 2px 0 4px;
    .dyn { color: $primary; margin-right: 4px; font-weight: 500; }
  }
  .poet-bio {
    font-size: 12px;
    color: $text-regular;
    line-height: 1.6;
  }
}

// ---- 诗人详情头 ----
.poet-detail-header {
  display: flex; align-items: baseline; gap: 10px;
  .pd-name { font-family: $font-song; font-size: 18px; font-weight: 700; color: $primary-deep; }
  .pd-meta { font-size: 13px; color: $text-regular; }
}
.poet-bio-full {
  font-size: 14px;
  color: $text-regular;
  line-height: 1.8;
  margin: 4px 0 16px;
  padding: 12px 16px;
  background: $page-bg;
  border-radius: $radius-base;
  border-left: 3px solid $primary-light;
}

// ---- 时间线事件卡 ----
.timeline-event {
  padding: 10px 14px;
  background: $primary-bg;
  border-radius: $radius-base;
  border-left: 3px solid $primary;
  .ev-title { font-size: 14px; font-weight: 600; color: $primary-deep; margin-bottom: 4px; }
  .ev-desc { font-size: 12px; color: $text-secondary; line-height: 1.7; }
}

.empty-wrap {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
}
</style>
