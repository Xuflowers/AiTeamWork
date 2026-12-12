/**
 * 路由配置
 * - /auth/login 登录页（公开）
 * - /auth/register 注册页（公开）
 * - 其他路由：路由守卫检查登录态
 */
import { createRouter, createWebHistory } from 'vue-router'
import { useUserStore } from '@/stores/user'

const routes = [
  { path: '/', redirect: '/poems' },

  // 公开
  { path: '/auth/login', component: () => import('@/views/auth/Login.vue'), meta: { public: true } },
  { path: '/auth/register', component: () => import('@/views/auth/Register.vue'), meta: { public: true } },

  // M2 诗词库（公开浏览）
  { path: '/poems', component: () => import('@/views/poems/PoemList.vue'), meta: { public: true } },

  // M3 闯关（USER）
  { path: '/challenge', component: () => import('@/views/challenge/ChallengeList.vue'), meta: { role: 'USER' } },
  // records 为静态路径，vue-router 静态段优先于 :levelIndex 参数段匹配
  { path: '/challenge/records', component: () => import('@/views/challenge/ChallengeRecords.vue'), meta: { role: 'USER' } },
  { path: '/challenge/:levelIndex', component: () => import('@/views/challenge/ChallengePlay.vue'), meta: { role: 'USER' } },

  // M4 复习（USER）
  { path: '/review', component: () => import('@/views/review/ReviewPlan.vue'), meta: { role: 'USER' } },
  { path: '/review/play', component: () => import('@/views/review/ReviewPlay.vue'), meta: { role: 'USER' } },

  // v1.5 AI 智能助手（USER）
  { path: '/ai/chat', component: () => import('@/views/ai/AIChat.vue'), meta: { role: 'USER' } },

  // M6 诗人生平时间线（公开）
  { path: '/poet-timeline', component: () => import('@/views/poet-timeline/PoetTimeline.vue'), meta: { public: true } },

  // M5 管理员（ADMIN）
  { path: '/admin', component: () => import('@/views/admin/UserManage.vue'), meta: { role: 'ADMIN' } },

  { path: '/:pathMatch(.*)*', redirect: '/poems' },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

// 路由守卫
router.beforeEach((to) => {
  const userStore = useUserStore()
  if (to.meta.public) return true
  if (!userStore.isLoggedIn) return { path: '/auth/login', query: { redirect: to.fullPath } }
  if (to.meta.role && userStore.user.role !== to.meta.role) return { path: '/poems' }
  return true
})

export default router
