<script setup>
import {
  ArrowDown,
  Expand,
  Fold,
  Menu,
  SwitchButton,
  UserFilled,
} from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import SidebarNav from './SidebarNav.vue'
import { useAuthStore } from '../stores/auth'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const collapsed = ref(false)
const mobileNavOpen = ref(false)

const currentDate = new Intl.DateTimeFormat('zh-CN', {
  month: 'long',
  day: 'numeric',
  weekday: 'long',
}).format(new Date())

const pageTitle = computed(() => route.meta.title || '管理平台')
const roleLabel = computed(() =>
  auth.user?.role === 'admin' ? '管理员' : '管理人员',
)

async function logout() {
  await auth.logout()
  ElMessage.success('已退出登录')
  router.replace({ name: 'login' })
}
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
  --sidebar-width: 244px;
  display: grid;
  min-height: 100vh;
  grid-template-columns: var(--sidebar-width) minmax(0, 1fr);
  background: var(--surface-100);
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
}

.topbar {
  position: sticky;
  z-index: 20;
  top: 0;
  display: flex;
  height: 68px;
  align-items: center;
  justify-content: space-between;
  gap: 24px;
  padding: 0 30px;
  border-bottom: 1px solid var(--line-200);
  background: rgba(249, 250, 249, 0.94);
  backdrop-filter: blur(14px);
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
  font-size: 16px;
  font-weight: 650;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.topbar-kicker {
  margin-bottom: 2px;
  color: var(--ink-500);
  font-family: var(--font-data);
  font-size: 9px;
  font-weight: 700;
  letter-spacing: 0.12em;
}

.topbar-meta {
  flex: 0 0 auto;
  gap: 18px;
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
  background: var(--surface-200);
}

.user-avatar {
  display: grid;
  width: 32px;
  height: 32px;
  place-items: center;
  border-radius: 6px;
  background: var(--ink-900);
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
  font-weight: 650;
}

.user-copy small {
  margin-top: 1px;
  color: var(--ink-500);
  font-size: 10px;
}

.content-area {
  width: min(100%, 1600px);
  margin: 0 auto;
  padding: 28px 30px 44px;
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
    padding: 22px 18px 34px;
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
  background: #101a21;
}
</style>

