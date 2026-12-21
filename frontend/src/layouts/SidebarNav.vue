<script setup>
import {
  Aim,
  Clock,
  Monitor,
  Odometer,
  Setting,
  VideoCamera,
  VideoPlay,
  Warning,
} from '@element-plus/icons-vue'
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'

import { getHealth } from '../api/system'

defineProps({
  collapsed: {
    type: Boolean,
    default: false,
  },
})

const route = useRoute()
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
  { path: '/video-sources', label: '视频源管理', icon: VideoCamera },
  { path: '/devices', label: '设备管理', icon: Monitor },
  { path: '/alarms', label: '告警管理', icon: Warning },
  { path: '/history', label: '历史记录', icon: Clock },
  { path: '/roi', label: 'ROI 配置', icon: Aim },
  { path: '/settings', label: '系统设置', icon: Setting },
]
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
        <span>ELEVATOR GUARD</span>
      </div>
    </div>

    <div v-show="!collapsed" class="nav-caption">工作区</div>
    <el-menu
      :default-active="route.path"
      :collapse="collapsed"
      :collapse-transition="false"
      class="side-menu"
      router
    >
      <el-menu-item
        v-for="item in menuItems"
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
  color: #f4f7f8;
  background:
    linear-gradient(90deg, transparent 0 49.7%, rgba(255, 255, 255, 0.035) 50%),
    #101a21;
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
  border: 1px solid rgba(255, 255, 255, 0.32);
  border-radius: 3px 3px 8px 8px;
  background: #18262f;
}

.door-line {
  position: absolute;
  top: 4px;
  bottom: 4px;
  left: 50%;
  width: 1px;
  background: rgba(255, 255, 255, 0.32);
}

.floor-light {
  position: absolute;
  top: 7px;
  left: 7px;
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #e7ad3d;
  box-shadow: 0 0 0 3px rgba(231, 173, 61, 0.12);
}

.brand-copy {
  display: flex;
  min-width: 0;
  flex-direction: column;
}

.brand-copy strong {
  overflow: hidden;
  color: #f4f7f8;
  font-family: var(--font-display);
  font-size: 16px;
  font-weight: 650;
  letter-spacing: 0.02em;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.brand-copy span {
  margin-top: 3px;
  color: #81939e;
  font-family: var(--font-data);
  font-size: 9px;
  letter-spacing: 0.18em;
}

.nav-caption {
  padding: 30px 12px 9px;
  color: #657781;
  font-family: var(--font-data);
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.14em;
}

.side-menu {
  border-right: 0;
  background: transparent;
}

.side-menu :deep(.el-menu-item) {
  height: 44px;
  margin: 3px 0;
  border-radius: 6px;
  color: #aebbc2;
  font-size: 14px;
}

.side-menu :deep(.el-menu-item:hover) {
  color: #ffffff;
  background: rgba(255, 255, 255, 0.06);
}

.side-menu :deep(.el-menu-item.is-active) {
  color: #ffffff;
  background: #1c3b3a;
}

.side-menu :deep(.el-menu-item.is-active::before) {
  position: absolute;
  left: 0;
  width: 3px;
  height: 20px;
  border-radius: 0 2px 2px 0;
  background: #54b9ad;
  content: '';
}

.side-menu :deep(.el-icon) {
  font-size: 18px;
}

.service-block {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: auto;
  padding: 14px 12px 2px;
  border-top: 1px solid rgba(255, 255, 255, 0.08);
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
  color: #dce5e9;
  font-size: 12px;
  font-weight: 600;
}

.service-block span:last-child {
  margin-top: 2px;
  color: #70828c;
  font-family: var(--font-data);
  font-size: 10px;
}

.sidebar-nav.collapsed .brand-block {
  justify-content: center;
  padding-inline: 0;
}
</style>

