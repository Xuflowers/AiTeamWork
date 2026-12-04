<!--
  用户管理页 · M5 管理员
  范围（issue #23 方案 A）：表格 + 分页 + 禁用/启用 + 状态标签（无新增/搜索/筛选）
  接口：GET /api/v1/admin/users、PATCH /api/v1/admin/users/{id}/status
  风格：渲染规约 §5.10 表格 + §6.6
-->
<template>
  <div class="user-manage">
    <el-card shadow="never">
      <template #header>
        <div class="card-title">用户管理</div>
      </template>

      <el-table :data="users" v-loading="loading" style="width: 100%">
        <el-table-column prop="username" label="用户名" min-width="140" />
        <el-table-column label="角色" width="120">
          <template #default="{ row }">
            <el-tag :type="row.role === 'ADMIN' ? 'warning' : 'info'" effect="plain">
              {{ row.role === 'ADMIN' ? '管理员' : '普通用户' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="row.status === 'ACTIVE' ? 'success' : 'danger'" effect="plain">
              {{ row.status === 'ACTIVE' ? '正常' : '已禁用' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="注册时间" width="200">
          <template #default="{ row }">
            {{ formatTime(row.created_at) }}
          </template>
        </el-table-column>
        <el-table-column label="操作" width="120" align="center">
          <template #default="{ row }">
            <el-button
              v-if="row.id !== currentUserId"
              size="small"
              :type="row.status === 'ACTIVE' ? 'danger' : 'success'"
              :disabled="togglingId === row.id"
              @click="onToggle(row)"
            >
              {{ row.status === 'ACTIVE' ? '禁用' : '启用' }}
            </el-button>
            <el-text v-else type="info" size="small">当前账号</el-text>
          </template>
        </el-table-column>
      </el-table>

      <div class="pagination-wrap">
        <el-pagination
          v-model:current-page="page"
          v-model:page-size="size"
          :total="total"
          :page-sizes="[10, 20, 50]"
          layout="total, sizes, prev, pager, next"
          background
          @current-change="load"
          @size-change="onSizeChange"
        />
      </div>
    </el-card>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { getUsers, updateUserStatus } from '@/api/admin'
import { useUserStore } from '@/stores/user'

const userStore = useUserStore()
const currentUserId = computed(() => userStore.user?.id ?? null)

const users = ref([])
const total = ref(0)
const page = ref(1)
const size = ref(20)
const loading = ref(false)
const togglingId = ref(null)

async function load() {
  loading.value = true
  try {
    const data = await getUsers({ page: page.value, size: size.value })
    users.value = data.list
    total.value = data.total
  } catch (err) {
    // 错误提示已由 request.js 拦截器统一弹出
  } finally {
    loading.value = false
  }
}

function onSizeChange() {
  page.value = 1
  load()
}

async function onToggle(row) {
  const target = row.status === 'ACTIVE' ? '禁用' : '启用'
  try {
    await ElMessageBox.confirm(`确定要${target}账号「${row.username}」吗？`, '确认操作', {
      confirmButtonText: target,
      cancelButtonText: '取消',
      type: 'warning',
    })
  } catch {
    return // 用户取消
  }

  togglingId.value = row.id
  try {
    await updateUserStatus(row.id, row.status === 'ACTIVE' ? 'DISABLED' : 'ACTIVE')
    ElMessage.success(`${target}成功`)
    await load()
  } catch (err) {
    // 错误提示已由 request.js 拦截器统一弹出
  } finally {
    togglingId.value = null
  }
}

function formatTime(iso) {
  if (!iso) return '-'
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  const pad = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`
}

onMounted(load)
</script>

<style lang="scss" scoped>
.user-manage {
  padding: 16px;
}

.card-title {
  font-family: "STSong", "SimSun", serif;
  font-size: 15px;
  font-weight: 700;
  color: var(--el-color-primary);
}

.pagination-wrap {
  display: flex;
  justify-content: flex-end;
  margin-top: 16px;
}
</style>
