<script setup>
import {
  ArrowDown,
  Bell,
  Expand,
  Fold,
  Menu,
  SwitchButton,
  UserFilled,
} from '@element-plus/icons-vue'
import { ElMessage, ElNotification } from 'element-plus'
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import SidebarNav from './SidebarNav.vue'
import {
  listNotifications,
  markAllNotificationsRead,
  markNotificationRead,
} from '../api/notifications'
import { useAuthStore } from '../stores/auth'
import { formatDateTime } from '../utils/format'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const collapsed = ref(false)
const mobileNavOpen = ref(false)
const notifications = ref([])
const unreadCount = ref(0)
const seenNotificationIds = new Set()
let notificationSocket
let notificationReconnectTimer
let notificationPollTimer
let componentActive = true

const currentDate = new Intl.DateTimeFormat('zh-CN', {
  month: 'long',
  day: 'numeric',
  weekday: 'long',
}).format(new Date())

const pageTitle = computed(() => route.meta.title || '管理平台')
const roleLabel = computed(() =>
  auth.user?.role === 'admin' ? '管理员' : '普通用户',
)

async function logout() {
  await auth.logout()
  ElMessage.success('已退出登录')
  router.replace({ name: 'login' })
}

function priorityLabel(value) {
  return { low: '低', normal: '普通', high: '高', urgent: '紧急' }[value] || value
}

async function openNotification(item) {
  if (!item.is_read) {
    try {
      await markNotificationRead(item.id)
      item.is_read = true
      unreadCount.value = Math.max(0, unreadCount.value - 1)
    } catch {
      // 保留未读状态，用户仍可进入目标页面。
    }
  }
  if (item.action_url) await router.push(item.action_url)
}

function popNotification(item) {
  if (
    seenNotificationIds.has(item.id) ||
    item.business_type !== 'work_order'
  ) {
    return
  }
  seenNotificationIds.add(item.id)
  ElNotification({
    title: item.title,
    message: `${item.content}\n优先级：${priorityLabel(item.priority)}。点击查看工单。`,
    type: item.priority === 'urgent' ? 'warning' : 'info',
    duration: 8000,
    onClick: () => openNotification(item),
  })
}

async function loadNotifications(popupUnread = false) {
  try {
    const data = await listNotifications({ page: 1, page_size: 30 })
    notifications.value = data.items
    unreadCount.value = data.unread_count
    if (popupUnread) {
      data.items.filter((item) => !item.is_read).slice(0, 3).forEach(popNotification)
    }
  } catch {
    // WebSocket 和下一次轮询会继续尝试同步通知。
  }
}

async function readAllNotifications() {
  try {
    await markAllNotificationsRead()
    notifications.value.forEach((item) => {
      item.is_read = true
    })
    unreadCount.value = 0
  } catch (error) {
    ElMessage.error(error?.response?.data?.message || '标记通知失败')
  }
}

function connectNotificationSocket() {
  if (!componentActive || !auth.token) return
  const protocol = window.location.protocol === 'https:' ? 'wss' : 'ws'
  notificationSocket = new WebSocket(
    `${protocol}://${window.location.host}/ws/notifications`,
  )
  notificationSocket.onopen = () => {
    notificationSocket.send(
      JSON.stringify({ type: 'auth', token: auth.token }),
    )
  }
  notificationSocket.onmessage = (event) => {
    let message
    try {
      message = JSON.parse(event.data)
    } catch {
      return
    }
    if (message.type === 'notification_channel_ready') {
      unreadCount.value = Number(message.data?.unread_count || 0)
      return
    }
    if (message.type !== 'notification' || !message.data) return
    const item = message.data
    if (!notifications.value.some((existing) => existing.id === item.id)) {
      notifications.value.unshift(item)
      unreadCount.value += 1
    }
    popNotification(item)
  }
  notificationSocket.onclose = () => {
    if (componentActive) {
      notificationReconnectTimer = window.setTimeout(
        connectNotificationSocket,
        5000,
      )
    }
  }
}

onMounted(() => {
  loadNotifications(true)
  connectNotificationSocket()
  notificationPollTimer = window.setInterval(() => {
    loadNotifications(false)
  }, 30000)
})

onBeforeUnmount(() => {
  componentActive = false
  window.clearTimeout(notificationReconnectTimer)
  window.clearInterval(notificationPollTimer)
  if (notificationSocket) {
    notificationSocket.onclose = null
    notificationSocket.close()
  }
})
</script>

<template>
  <div class="admin-layout" :class="{ 'sidebar-collapsed': collapsed }">
    <aside class="desktop-sidebar">
      <SidebarNav :collapsed="collapsed" />
    </aside>

    <section class="workspace">
      <header class="topbar">
        <div class="topbar-leading">
          <el-button
            class="mobile-menu-button"
            :icon="Menu"
            circle
            aria-label="打开导航"
            title="打开导航"
            @click="mobileNavOpen = true"
          />
          <el-button
            class="collapse-button"
            :icon="collapsed ? Expand : Fold"
            text
            circle
            :aria-label="collapsed ? '展开导航' : '折叠导航'"
            :title="collapsed ? '展开导航' : '折叠导航'"
            @click="collapsed = !collapsed"
          />
          <div>
            <span class="topbar-kicker">电梯安全监控中心</span>
            <strong>{{ pageTitle }}</strong>
          </div>
        </div>

        <div class="topbar-meta">
          <el-popover placement="bottom-end" :width="380" trigger="click">
            <template #reference>
              <el-badge :value="unreadCount" :hidden="unreadCount === 0" :max="99">
                <button
                  class="notification-trigger"
                  type="button"
                  aria-label="通知中心"
                  title="通知中心"
                >
                  <el-icon><Bell /></el-icon>
                </button>
              </el-badge>
            </template>
            <div class="notification-panel">
              <div class="notification-panel-head">
                <div>
                  <strong>通知中心</strong>
                  <span>{{ unreadCount }} 条未读</span>
                </div>
                <el-button
                  v-if="unreadCount"
                  text
                  size="small"
                  @click="readAllNotifications"
                >
                  全部已读
                </el-button>
              </div>
              <div v-if="notifications.length" class="notification-list">
                <button
                  v-for="item in notifications"
                  :key="item.id"
                  type="button"
                  class="notification-item"
                  :class="{ unread: !item.is_read }"
                  @click="openNotification(item)"
                >
                  <span class="notification-dot" />
                  <span class="notification-copy">
                    <strong>{{ item.title }}</strong>
                    <span>{{ item.content }}</span>
                    <small>
                      {{ priorityLabel(item.priority) }}优先级 ·
                      {{ formatDateTime(item.created_at) }}
                    </small>
                  </span>
                </button>
              </div>
              <div v-else class="notification-empty">暂无通知</div>
            </div>
          </el-popover>
          <span class="topbar-date">{{ currentDate }}</span>
          <el-dropdown trigger="click">
            <button class="user-trigger" type="button">
              <span class="user-avatar">
                <el-icon><UserFilled /></el-icon>
              </span>
              <span class="user-copy">
                <strong>{{ auth.user?.username || '用户' }}</strong>
                <small>{{ roleLabel }}</small>
              </span>
              <el-icon><ArrowDown /></el-icon>
            </button>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item :icon="SwitchButton" @click="logout">
                  退出登录
                </el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
      </header>

      <main class="content-area">
        <RouterView />
      </main>
    </section>

    <el-drawer
      v-model="mobileNavOpen"
      direction="ltr"
      :with-header="false"
      size="270px"
      class="mobile-nav-drawer"
    >
      <SidebarNav @click="mobileNavOpen = false" />
    </el-drawer>
  </div>
</template>

<style scoped>
.admin-layout {
  --sidebar-width: 232px;
  display: grid;
  min-height: 100vh;
  grid-template-columns: var(--sidebar-width) minmax(0, 1fr);
  background: var(--surface-50);
  transition: grid-template-columns 180ms ease;
}

.admin-layout.sidebar-collapsed {
  --sidebar-width: 76px;
}

.desktop-sidebar {
  position: sticky;
  top: 0;
  height: 100vh;
  min-height: 0;
  overflow: hidden;
}

.workspace {
  min-width: 0;
  background: var(--workspace-bg);
}

.topbar {
  position: sticky;
  z-index: 20;
  top: 0;
  display: flex;
  height: 64px;
  align-items: center;
  justify-content: space-between;
  gap: 24px;
  padding: 0 28px;
  border-bottom: 1px solid var(--line-200);
  background: rgba(227, 234, 240, 0.96);
  box-shadow: 0 1px 0 rgba(255, 255, 255, 0.38) inset;
  backdrop-filter: blur(10px);
}

.topbar-leading,
.topbar-meta,
.user-trigger {
  display: flex;
  align-items: center;
}

.topbar-leading {
  min-width: 0;
  gap: 10px;
}

.topbar-leading > div {
  display: flex;
  min-width: 0;
  flex-direction: column;
}

.topbar-leading strong {
  overflow: hidden;
  color: var(--ink-900);
  font-family: var(--font-display);
  font-size: 15px;
  font-weight: 700;
  letter-spacing: -0.01em;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.topbar-kicker {
  margin-bottom: 1px;
  color: var(--ink-500);
  font-size: 10px;
  font-weight: 500;
  letter-spacing: 0.08em;
}

.topbar-meta {
  flex: 0 0 auto;
  gap: 12px;
}

.notification-trigger {
  display: grid;
  width: 34px;
  height: 34px;
  place-items: center;
  border: 1px solid var(--line-200);
  border-radius: 50%;
  background: var(--panel);
  color: var(--ink-700);
  cursor: pointer;
}

.notification-trigger:hover {
  border-color: var(--blue-600);
  color: var(--blue-700);
}

.notification-panel-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding-bottom: 10px;
  border-bottom: 1px solid var(--line-100);
}

.notification-panel-head > div {
  display: flex;
  align-items: baseline;
  gap: 8px;
}

.notification-panel-head strong {
  color: var(--ink-900);
  font-size: 14px;
}

.notification-panel-head span {
  color: var(--ink-500);
  font-size: 11px;
}

.notification-list {
  max-height: 380px;
  overflow-y: auto;
  margin: 6px -8px -8px;
}

.notification-item {
  display: grid;
  width: 100%;
  grid-template-columns: 8px minmax(0, 1fr);
  gap: 9px;
  padding: 12px 8px;
  border: 0;
  border-bottom: 1px solid var(--line-100);
  background: transparent;
  color: inherit;
  text-align: left;
  cursor: pointer;
}

.notification-item:hover {
  background: var(--surface-50);
}

.notification-dot {
  width: 7px;
  height: 7px;
  margin-top: 5px;
  border-radius: 50%;
  background: transparent;
}

.notification-item.unread .notification-dot {
  background: var(--orange-600);
}

.notification-copy {
  display: flex;
  min-width: 0;
  flex-direction: column;
}

.notification-copy strong {
  color: var(--ink-800);
  font-size: 12px;
}

.notification-copy span {
  margin-top: 4px;
  color: var(--ink-600);
  font-size: 11px;
  line-height: 1.55;
}

.notification-copy small {
  margin-top: 5px;
  color: var(--ink-500);
  font-size: 10px;
}

.notification-empty {
  padding: 32px 10px 22px;
  color: var(--ink-500);
  text-align: center;
  font-size: 12px;
}

.topbar-date {
  color: var(--ink-500);
  font-size: 12px;
}

.user-trigger {
  gap: 10px;
  padding: 5px 7px;
  border: 0;
  border-radius: 6px;
  background: transparent;
  color: var(--ink-700);
  cursor: pointer;
}

.user-trigger:hover {
  background: var(--surface-100);
}

.user-avatar {
  display: grid;
  width: 32px;
  height: 32px;
  place-items: center;
  border-radius: 50%;
  background: var(--blue-700);
  color: #fff;
}

.user-copy {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
}

.user-copy strong {
  color: var(--ink-800);
  font-size: 12px;
  font-weight: 600;
}

.user-copy small {
  margin-top: 1px;
  color: var(--ink-500);
  font-size: 10px;
}

.content-area {
  width: min(100%, 1560px);
  margin: 0 auto;
  padding: 26px 28px 42px;
}

.mobile-menu-button {
  display: none;
}

@media (max-width: 960px) {
  .admin-layout,
  .admin-layout.sidebar-collapsed {
    grid-template-columns: minmax(0, 1fr);
  }

  .desktop-sidebar,
  .collapse-button,
  .topbar-date {
    display: none;
  }

  .mobile-menu-button {
    display: inline-flex;
  }

  .topbar {
    padding: 0 18px;
  }

  .content-area {
    padding: 20px 18px 34px;
  }
}

@media (max-width: 560px) {
  .topbar {
    height: 62px;
  }

  .user-copy,
  .user-trigger > .el-icon:last-child {
    display: none;
  }

  .content-area {
    padding: 18px 12px 30px;
  }
}
</style>

<style>
.mobile-nav-drawer .el-drawer__body {
  padding: 0;
  background: var(--surface-50);
}
</style>

