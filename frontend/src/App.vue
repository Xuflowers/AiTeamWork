<template>
  <div class="poetry-platform">
    <el-container v-if="isLoggedIn">
      <el-header>
        <div class="logo">古诗词平台</div>
        <div class="user-info">
          <span>{{ user.username }} ({{ user.role }})</span>
          <el-button size="small" text @click="logout">登出</el-button>
        </div>
      </el-header>
      <el-container>
        <el-aside width="180px">
          <el-menu :default-active="$route.path" router>
            <!-- 普通用户 -->
            <el-menu-item v-if="user.role === 'USER'" index="/poems">诗词库</el-menu-item>
            <el-menu-item v-if="user.role === 'USER'" index="/challenge">闯关</el-menu-item>
            <el-menu-item v-if="user.role === 'USER'" index="/review">复习</el-menu-item>
            <el-menu-item v-if="user.role === 'USER'" index="/poet-timeline">诗人生平</el-menu-item>
            <!-- 管理员 -->
            <el-menu-item v-if="user.role === 'ADMIN'" index="/poems">诗词库管理</el-menu-item>
            <el-menu-item v-if="user.role === 'ADMIN'" index="/admin">用户管理</el-menu-item>
            <el-menu-item v-if="user.role === 'ADMIN'" index="/poet-timeline">诗人档案</el-menu-item>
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
    <router-view v-else />
  </div>
</template>

<script setup>
import { useRouter } from 'vue-router'
import { useUserStore } from '@/stores/user'

const userStore = useUserStore()
const router = useRouter()
const { user, isLoggedIn } = userStore

async function logout() {
  await userStore.logout()
  router.push('/auth/login')
}
</script>

<style lang="scss">
.poetry-platform { height: 100vh; }
.logo { font-size: 20px; font-weight: bold; color: #fff; line-height: 60px; }
.user-info { float: right; color: #fff; line-height: 60px; }
</style>
