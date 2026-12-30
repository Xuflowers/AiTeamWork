/**
 * 路由配置
 * - /auth/login 登录页（公开）
 * - /auth/register 注册页（公开）
 * - meta.public: true  → 完全公开，未登录可访问
 * - meta.role: 'X'     → 需要登录且角色必须是 X
 * - meta.needAuth: true → 只要求登录，不限角色（AI 助手用这个）
 * - 无上述 meta        → 兜底按登录态处理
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

  // v1.5 AI 智能助手（仅要求登录，不限角色）
  //
  // 用 needAuth 而不是 role: 'USER'：后端四个 AI 接口（#24–#27）都是
  // `@permission_classes([IsAuthenticated])`，只校验登录态、不区分角色。
  // 前端若锁成 role:'USER'，管理员会被守卫弹回 /poems —— 但管理员同样需要
  // 查诗词典故、核对赏析（issue #54）。前端不该加后端没有的限制。
  { path: '/ai/chat', component: () => import('@/views/ai/AIChat.vue'), meta: { needAuth: true } },

  // M6 诗人生平时间线（公开）
  { path: '/poet-timeline', component: () => import('@/views/poet-timeline/PoetTimeline.vue'), meta: { public: true } },

  // M5 管理员（ADMIN）
  { path: '/admin', component: () => import('@/views/admin/UserManage.vue'), meta: { role: 'ADMIN' } },
  // v1.6 资料管理（RAG 知识库，上传/预览/入库/删除）
  { path: '/admin/documents', component: () => import('@/views/admin/Documents.vue'), meta: { role: 'ADMIN' } },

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
