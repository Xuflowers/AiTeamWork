<!--
  M6 诗人生平时间线
  负责人：Xuflowers（我） — feature/m4m6 分支
  后端：GET /api/v1/poets/（诗人列表）
        GET /api/v1/poets/{id}/（详情 + 事件时间线，按 year 升序）
  SPEC 参考：docs/技术规范.md §3.1 poet_events 表 + G13 兜底（无 place 时仅展示时间线）
-->
<template>
  <div class="poet-timeline">
    <h2>📜 诗人生平时间线</h2>

    <!-- 诗人列表 -->
    <el-input
      v-model="keyword"
      placeholder="搜索诗人姓名"
      style="width: 300px; margin: 16px 0;"
      @keyup.enter="loadPoets"
    >
      <template #append>
        <el-button @click="loadPoets">搜索</el-button>
      </template>
    </el-input>

    <el-select v-model="selectedDynasty" placeholder="按朝代筛选" clearable style="margin-left: 12px" @change="loadPoets">
      <el-option label="先秦" value="先秦" />
      <el-option label="汉" value="汉" />
      <el-option label="唐" value="唐" />
      <el-option label="宋" value="宋" />
      <el-option label="元" value="元" />
      <el-option label="明" value="明" />
      <el-option label="清" value="清" />
    </el-select>

    <el-row :gutter="16" style="margin-top: 16px">
      <!-- 左侧：诗人卡片列表 -->
      <el-col :span="8">
        <el-card>
          <template #header>诗人（{{ poets.length }}）</template>
          <div v-if="poets.length === 0 && !loading">
            <el-empty description="暂无诗人数据，请先在后台录入" />
          </div>
          <div v-else>
            <div
              v-for="p in poets"
              :key="p.id"
              class="poet-card"
              :class="{ active: currentPoet && currentPoet.id === p.id }"
              @click="selectPoet(p.id)"
            >
              <div class="poet-name">{{ p.name }}</div>
              <div class="poet-meta">{{ p.dynasty }}
                <span v-if="p.birth_year || p.death_year">（{{ p.birth_year || '?' }}–{{ p.death_year || '?' }}）</span>
              </div>
              <div class="poet-bio" v-if="p.bio">{{ p.bio.slice(0, 40) }}{{ p.bio.length > 40 ? '…' : '' }}</div>
            </div>
          </div>
        </el-card>
      </el-col>

      <!-- 右侧：时间线 -->
      <el-col :span="16">
        <el-card v-if="currentPoet">
          <template #header>
            <div class="timeline-header">
              <strong>{{ currentPoet.name }}</strong>
              <span style="color: #909399; margin-left: 8px">{{ currentPoet.dynasty }}</span>
              <span style="color: #909399; margin-left: 8px" v-if="currentPoet.birth_year || currentPoet.death_year">
                {{ currentPoet.birth_year || '?' }}–{{ currentPoet.death_year || '?' }}
              </span>
            </div>
          </template>
          <div v-if="currentPoet.bio" style="color: #606266; margin-bottom: 16px; line-height: 1.7">{{ currentPoet.bio }}</div>

          <el-timeline v-if="currentPoet.events && currentPoet.events.length">
            <el-timeline-item
              v-for="ev in currentPoet.events"
              :key="ev.id"
              :timestamp="ev.year + ' 年'"
              placement="top"
            >
              <div class="event-title">{{ ev.title }}</div>
              <div class="event-desc" v-if="ev.description">{{ ev.description }}</div>
            </el-timeline-item>
          </el-timeline>
          <el-empty v-else description="暂无生平事件" />
        </el-card>
        <el-card v-else>
          <el-empty description="请从左侧选择一位诗人" />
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
    poets.value = await request.get('/poets/', { params })
  } finally {
    loading.value = false
  }
}

async function selectPoet(id) {
  currentPoet.value = await request.get(`/poets/${id}/`)
}

onMounted(loadPoets)
</script>

<style scoped>
.poet-card { cursor: pointer; padding: 10px 4px; border-bottom: 1px solid #f0f0f0; transition: background 0.15s; }
.poet-card:hover { background: #f5f7fa; }
.poet-card.active { background: #ecf5ff; border-left: 3px solid #409eff; padding-left: 7px; }
.poet-name { font-size: 16px; font-weight: bold; }
.poet-meta { color: #909399; font-size: 13px; margin: 2px 0 4px; }
.poet-bio { color: #606266; font-size: 13px; }
.timeline-header { font-size: 16px; }
.event-title { font-weight: bold; margin-bottom: 4px; }
.event-desc { color: #606266; font-size: 13px; line-height: 1.6; }
</style>
