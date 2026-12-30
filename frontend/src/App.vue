<template>
  <div class="poetry-platform">
    <!-- 登录/注册页：居中卡片，无导航（优先判断，已登录访问也会重定向走公开卡片） -->
    <router-view v-if="isAuthPage" />

    <!-- 已登录：完整骨架（顶栏 + 侧边栏 + 内容） -->
    <el-container v-else-if="isLoggedIn" class="app-layout">
      <el-header class="app-header">
        <div class="logo" @click="$router.push('/poems')">古诗词平台</div>
        <div class="user-info">
          <span>{{ user.username }}（{{ user.role === 'ADMIN' ? '管理员' : '普通用户' }}）</span>
          <el-button size="small" text @click="logout" style="margin-left: 12px;">登出</el-button>
        </div>
      </el-header>
      <el-container>
        <el-aside width="180px">
          <el-menu :default-active="$route.path" router>
            <template v-if="user.role === 'USER'">
              <el-menu-item index="/poems">诗词库</el-menu-item>
              <el-menu-item index="/challenge">闯关</el-menu-item>
              <el-menu-item index="/review">复习</el-menu-item>
              <el-menu-item index="/ai/chat">AI 助手</el-menu-item>
              <el-menu-item index="/poet-timeline">诗人生平</el-menu-item>
            </template>
            <template v-else>
              <el-menu-item index="/poems">诗词库管理</el-menu-item>
              <el-menu-item index="/admin">用户管理</el-menu-item>
              <el-menu-item index="/admin/documents">资料管理</el-menu-item>
              <el-menu-item index="/ai/chat">AI 助手</el-menu-item>
              <el-menu-item index="/poet-timeline">诗人档案</el-menu-item>
            </template>
          </el-menu>
        </el-aside>
        <el-main>
          <router-view v-slot="{ Component }">
            <transition name="fade" mode="out-in">
              <component :is="Component" />
            </transition>
          </router-view>
        </el-main>
      </el-container>
    </el-container>

    <!-- 未登录 · 登录/注册页：居中卡片，无导航 -->
    <el-container v-else class="app-layout">
      <el-header class="app-header">
        <div class="logo" @click="$router.push('/poems')">古诗词平台</div>
        <div class="public-nav">
          <router-link to="/poems">诗词库</router-link>
          <router-link to="/poet-timeline">诗人档案</router-link>
        </div>
        <div class="user-info">
          <el-button size="small" text @click="$router.push('/auth/login')">登录</el-button>
          <el-button size="small" type="primary" plain @click="$router.push('/auth/register')">注册</el-button>
        </div>
      </el-header>
      <el-main>
        <router-view v-slot="{ Component }">
          <transition name="fade" mode="out-in">
            <component :is="Component" />
          </transition>
        </router-view>
      </el-main>
    </el-container>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { storeToRefs } from 'pinia'
import { useUserStore } from '@/stores/user'

const userStore = useUserStore()
const router = useRouter()
const route = useRoute()
const { user, isLoggedIn } = storeToRefs(userStore)

const isAuthPage = computed(() => ['/auth/login', '/auth/register'].includes(route.path))

async function logout() {
  await userStore.logout()
  router.push('/auth/login')
}
</script>

<style lang="scss" scoped>
.poetry-platform {
  height: 100vh;
  display: flex;
  flex-direction: column;
  overflow: hidden;        // 根级禁页面滚动
}

// Element Plus 骨架层必须锁死高度 + flex column
.app-layout {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
  overflow: hidden;        // 防顶栏以下溢出
}

// 内层 el-container（aside + main）也要锁死
:deep(.el-container) {
  flex: 1;
  min-height: 0;
  overflow: hidden;
}

:deep(.el-aside) {
  height: 100%;
  overflow-y: auto;        // 侧边栏长菜单内部滚
}

:deep(.el-main) {
  height: 100%;
  overflow-y: auto;       // 默认允许页面滚，需要禁滚的页面自己设 overflow:hidden
  padding: 12px 16px;
  background-color: transparent;
}

.app-header {
  flex-shrink: 0;
  display: flex;
  align-items: center;
  justify-content: space-between;
  background: $primary-bg;
  border-bottom: 1px solid $border-light;
}

.logo {
  cursor: pointer;
}

.public-nav {
  display: flex;
  gap: 24px;
  align-items: center;
  flex: 1;
  justify-content: center;

  a {
    color: #6b5a44;
    font-size: 14px;
    text-decoration: none;

    &:hover {
      color: #8b4513;
    }

    &.router-link-active {
      color: #8b4513;
      font-weight: 500;
    }
  }
}

.user-info {
  display: flex;
  align-items: center;
}
</style>
