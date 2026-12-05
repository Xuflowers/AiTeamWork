<!--
  M6 诗人生平时间线
  负责人：Xuflowers（我）
  规约：docs/渲染风格规约.md §6.7 页面布局 + §5.7 时间线
-->
<template>
  <div class="page poet-timeline-page">
    <h2>📜 诗人生平时间线</h2>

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

    <el-row :gutter="16" class="content-row">
      <!-- 左侧：诗人列表（§6.7 + §5.6）---->
      <el-col :span="8">
        <el-card>
          <template #header>诗人 · {{ poets.length }}</template>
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
              <div v-if="p.bio" class="poet-bio">{{ p.bio.slice(0, 40) }}{{ p.bio.length > 40 ? '…' : '' }}</div>
            </div>
          </div>
        </el-card>
      </el-col>

      <!-- 右侧：时间线（§5.7）---->
      <el-col :span="16">
        <el-card v-if="currentPoet">
          <template #header>
            <div class="poet-detail-header">
              <span class="pd-name">{{ currentPoet.name }}</span>
              <span class="pd-meta">{{ currentPoet.dynasty }}
                <span v-if="currentPoet.birth_year || currentPoet.death_year">· {{ currentPoet.birth_year || '?' }}–{{ currentPoet.death_year || '?' }}</span>
              </span>
            </div>
          </template>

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
        </el-card>
        <el-card v-else>
          <el-empty description="← 请从左侧选择一位诗人" />
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import request from '@/api/request'

const poets = ref([])
const currentPoet = ref(null)
const keyword = ref('')
const selectedDynasty = ref('')
const loading = ref(false)

async function loadPoets() {
  loading.value = true
  const params = {}
  if (keyword.value) params.keyword = keyword.value
  if (selectedDynasty.value) params.dynasty = selectedDynasty.value
  try {
    const data = await request.get('/poets/', { params })
    // 返回 { list, total, page, ... }，取 list
    poets.value = data.list || []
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
// ---- 页面骨架 ----
.page { max-width: 1200px; margin: 0 auto; padding: 24px 16px; }

// ---- 筛选条 ----
.filter-bar {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 16px;
  .filter-search { width: 360px; }
  .filter-dynasty { width: 140px; }
}
.content-row { margin-top: 0; }

// ---- 诗人卡（§5.6 简化版 — 无 hover 上浮）----
.poet-list { display: flex; flex-direction: column; }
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
  margin: 12px 0 20px;
  padding: 12px 16px;
  background: $page-bg;
  border-radius: $radius-base;
  border-left: 3px solid $primary-light;
}

// ---- 时间线事件卡（§5.7）----
.timeline-event {
  padding: 10px 14px;
  background: $primary-bg;
  border-radius: $radius-base;
  border-left: 3px solid $primary;
  .ev-title { font-size: 14px; font-weight: 600; color: $primary-deep; margin-bottom: 4px; }
  .ev-desc { font-size: 12px; color: $text-secondary; line-height: 1.7; }
}

.empty-wrap { padding: 16px 0; }
</style>
