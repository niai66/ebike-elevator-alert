<script setup>
import {
  Aim,
  Clock,
  Odometer,
  Setting,
  Tickets,
  UserFilled as UserIcon,
  VideoCamera,
  VideoPlay,
  Warning,
} from '@element-plus/icons-vue'
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'

import { getHealth } from '../api/system'
import { useAuthStore } from '../stores/auth'

defineProps({
  collapsed: {
    type: Boolean,
    default: false,
  },
})

const route = useRoute()
const auth = useAuthStore()
const serviceState = ref('checking')
let healthTimer

async function checkHealth() {
  serviceState.value = 'checking'
  try {
    await getHealth()
    serviceState.value = 'online'
  } catch {
    serviceState.value = 'offline'
  }
}

onMounted(() => {
  checkHealth()
  healthTimer = window.setInterval(checkHealth, 30000)
})

onBeforeUnmount(() => {
  window.clearInterval(healthTimer)
})

const menuItems = [
  { path: '/dashboard', label: '仪表盘', icon: Odometer },
  { path: '/monitoring', label: '实时监控', icon: VideoPlay },
  { path: '/video-sources', label: '摄像头管理', icon: VideoCamera },
  { path: '/alarms', label: '告警管理', icon: Warning },
  { path: '/work-orders', label: '物业工单', icon: Tickets },
  { path: '/history', label: '历史记录', icon: Clock },
  { path: '/users', label: '用户管理', icon: UserIcon, adminOnly: true },
  { path: '/roi', label: 'ROI 配置', icon: Aim, adminOnly: true },
  { path: '/settings', label: '系统设置', icon: Setting, adminOnly: true },
]
const visibleMenuItems = computed(() =>
  menuItems.filter((item) => !item.adminOnly || auth.isAdmin),
)
</script>

<template>
  <div class="sidebar-nav" :class="{ collapsed }">
    <div class="brand-block">
      <div class="brand-glyph" aria-hidden="true">
        <span class="door-line" />
        <span class="floor-light" />
      </div>
      <div v-show="!collapsed" class="brand-copy">
        <strong>电梯安全监控</strong>
        <span>物业安全管理</span>
      </div>
    </div>

    <el-menu
      :default-active="route.path"
      :collapse="collapsed"
      :collapse-transition="false"
      class="side-menu"
      router
    >
      <el-menu-item
        v-for="item in visibleMenuItems"
        :key="item.path"
        :index="item.path"
      >
        <el-icon><component :is="item.icon" /></el-icon>
        <template #title>{{ item.label }}</template>
      </el-menu-item>
    </el-menu>

    <div class="service-block" :class="{ 'is-compact': collapsed }">
      <span class="service-dot" :class="serviceState" />
      <div v-show="!collapsed">
        <strong>
          {{
            serviceState === 'online'
              ? '服务在线'
              : serviceState === 'checking'
                ? '正在检查'
                : '服务离线'
          }}
        </strong>
        <span>FastAPI · v1.0</span>
      </div>
    </div>
  </div>
</template>

<style scoped>
.sidebar-nav {
  display: flex;
  height: 100%;
  min-height: 0;
  flex-direction: column;
  padding: 22px 14px 18px;
  border-right: 1px solid var(--line-200);
  background: var(--surface-50);
  color: var(--ink-800);
}

.brand-block {
  display: flex;
  min-height: 54px;
  align-items: center;
  gap: 13px;
  padding: 0 8px;
}

.brand-glyph {
  position: relative;
  width: 38px;
  height: 42px;
  flex: 0 0 38px;
  border: 1px solid #27363e;
  border-radius: 3px 3px 8px 8px;
  background: var(--panel);
}

.door-line {
  position: absolute;
  top: 4px;
  bottom: 4px;
  left: 50%;
  width: 1px;
  background: #aab7be;
}

.floor-light {
  position: absolute;
  top: 7px;
  left: 7px;
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #d6532f;
}

.brand-copy {
  display: flex;
  min-width: 0;
  flex-direction: column;
}

.brand-copy strong {
  overflow: hidden;
  color: var(--ink-900);
  font-family: var(--font-display);
  font-size: 16px;
  font-weight: 700;
  letter-spacing: 0.01em;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.brand-copy span {
  margin-top: 3px;
  color: var(--ink-500);
  font-size: 11px;
}

.side-menu {
  min-height: 0;
  flex: 1;
  overflow-y: auto;
  margin-top: 20px;
  border-right: 0;
  background: transparent;
}

.side-menu :deep(.el-menu-item) {
  height: 42px;
  margin: 2px 0;
  border-radius: 6px;
  color: var(--ink-600);
  font-size: 14px;
  font-weight: 500;
}

.side-menu :deep(.el-menu-item:hover) {
  color: var(--blue-800);
  background: var(--blue-50);
}

.side-menu :deep(.el-menu-item.is-active) {
  color: var(--blue-800);
  background: var(--blue-100);
  font-weight: 600;
}

.side-menu :deep(.el-icon) {
  font-size: 17px;
}

.service-block {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: auto;
  padding: 14px 12px 2px;
  border-top: 1px solid var(--line-100);
}

.service-block.is-compact {
  justify-content: center;
  padding-inline: 0;
}

.service-dot {
  width: 8px;
  height: 8px;
  flex: 0 0 8px;
  border-radius: 50%;
  background: #7b8790;
}

.service-dot.online {
  background: #4ab5a4;
  box-shadow: 0 0 0 4px rgba(74, 181, 164, 0.12);
}

.service-dot.offline {
  background: #d7794c;
  box-shadow: 0 0 0 4px rgba(215, 121, 76, 0.12);
}

.service-block div {
  display: flex;
  flex-direction: column;
}

.service-block strong {
  color: var(--ink-700);
  font-size: 12px;
  font-weight: 600;
}

.service-block span:last-child {
  margin-top: 2px;
  color: var(--ink-500);
  font-family: var(--font-data);
  font-size: 10px;
}

.sidebar-nav.collapsed .brand-block {
  justify-content: center;
  padding-inline: 0;
}
</style>

