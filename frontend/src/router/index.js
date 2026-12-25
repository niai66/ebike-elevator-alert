import { createRouter, createWebHistory } from 'vue-router'

import { pinia } from '../stores'
import { useAuthStore } from '../stores/auth'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: '/login',
      name: 'login',
      component: () => import('../views/LoginView.vue'),
      meta: { public: true, title: '登录' },
    },
    {
      path: '/',
      component: () => import('../layouts/AdminLayout.vue'),
      redirect: '/dashboard',
      children: [
        {
          path: 'dashboard',
          name: 'dashboard',
          component: () => import('../views/DashboardView.vue'),
          meta: { title: '仪表盘' },
        },
        {
          path: 'monitoring',
          name: 'monitoring',
          component: () => import('../views/MonitoringView.vue'),
          meta: { title: '实时监控' },
        },
        {
          path: 'video-sources',
          name: 'video-sources',
          component: () => import('../views/VideoSourcesView.vue'),
          meta: { title: '摄像头管理' },
        },
        {
          path: 'alarms',
          name: 'alarms',
          component: () => import('../views/AlarmsView.vue'),
          meta: { title: '告警管理' },
        },
        {
          path: 'work-orders',
          name: 'work-orders',
          component: () => import('../views/WorkOrdersView.vue'),
          meta: { title: '物业工单' },
        },
        {
          path: 'history',
          name: 'history',
          component: () => import('../views/HistoryView.vue'),
          meta: { title: '历史记录' },
        },
        {
          path: 'users',
          name: 'users',
          component: () => import('../views/UsersView.vue'),
          meta: { title: '用户管理', adminOnly: true },
        },
        {
          path: 'roi',
          name: 'roi',
          component: () => import('../views/RoiConfigView.vue'),
          meta: { title: 'ROI 配置', adminOnly: true },
        },
        {
          path: 'settings',
          name: 'settings',
          component: () => import('../views/SettingsView.vue'),
          meta: { title: '系统设置', adminOnly: true },
        },
      ],
    },
    {
      path: '/:pathMatch(.*)*',
      redirect: '/dashboard',
    },
  ],
})

router.beforeEach(async (to) => {
  document.title = `${to.meta.title || '管理平台'} · 电瓶车入梯告警系统`
  const auth = useAuthStore(pinia)

  if (to.meta.public) {
    if (to.name === 'login' && auth.token) {
      return { name: 'dashboard' }
    }
    return true
  }

  if (!auth.token) {
    return {
      name: 'login',
      query: { redirect: to.fullPath },
    }
  }

  if (!auth.user) {
    try {
      await auth.loadCurrentUser()
    } catch {
      auth.clearSession()
      return {
        name: 'login',
        query: { redirect: to.fullPath },
      }
    }
  }
  if (to.meta.adminOnly && !auth.isAdmin) {
    return { name: 'dashboard' }
  }
  return true
})

export default router

