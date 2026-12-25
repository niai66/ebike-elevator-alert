<script setup>
import {
  Aim,
  Bell,
  Connection,
  MuteNotification,
  Refresh,
  VideoPause,
  VideoCamera,
  VideoPlay,
  Warning,
} from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import {
  computed,
  onBeforeUnmount,
  onMounted,
  ref,
  watch,
} from 'vue'
import { useRoute } from 'vue-router'

import {
  createStreamTicket,
  getDetectionStatus,
  listDetectionTasks,
  startDetection,
  stopDetection,
} from '../api/detection'
import { listAllVideoSources } from '../api/videos'
import PageHeader from '../components/PageHeader.vue'
import StatusPill from '../components/StatusPill.vue'
import { useAlarmSound } from '../composables/useAlarmSound'
import { useAuthStore } from '../stores/auth'
import { getErrorMessage } from '../utils/errors'
import { formatClassName, formatDateTime, formatTrackId } from '../utils/format'
import { statusLabel } from '../utils/status'

const route = useRoute()
const auth = useAuthStore()
const sources = ref([])
const selectedSourceId = ref(null)
const loadingSources = ref(false)
const taskId = ref(null)
const taskStatus = ref('')
const taskError = ref('')
const pageError = ref('')
const starting = ref(false)
const stopping = ref(false)
const streamUrl = ref('')
const detections = ref([])
const alarmEvents = ref([])
const socketState = ref('idle')
const seenAlarmKeys = new Set()
const activeAlarmTrackIds = new Set()
let socket
let statusTimer
let reconnectTimer
let reconnectAttempts = 0
let componentActive = true

const {
  soundEnabled,
  startAlarmSpeech,
  stopAlarmSpeech,
  toggleAlarmSound,
  unlockAlarmSound,
} = useAlarmSound()

const terminalStatuses = new Set(['completed', 'failed', 'stopped'])
const busyStatuses = new Set(['queued', 'running', 'stopping'])

const selectedSource = computed(
  () => sources.value.find((item) => item.id === selectedSourceId.value) || null,
)
const idleTitle = computed(() => {
  if (!auth.isAdmin) return '暂无已授权查看的运行任务'
  if (!selectedSource.value) return '请选择监控设备'
  if (!selectedSource.value.enabled) return '设备配置已停用'
  if (!selectedSource.value.roi_config) return '尚未配置 ROI'
  return '设备已就绪，等待开始实时监控'
})
const selectedSourceMeta = computed(() => {
  const source = selectedSource.value
  if (!source) return ''
  if (source.source_type === 'rtsp') {
    return `RTSP · ${source.location || source.elevator_name || '实时视频流'}`
  }
  return `${source.fps || '—'} FPS · ${source.duration_seconds || '—'} 秒`
})
const hasTask = computed(() => Boolean(taskId.value))
const taskActive = computed(() => busyStatuses.has(taskStatus.value))
const canStart = computed(
  () =>
    auth.isAdmin &&
    selectedSource.value?.enabled &&
    selectedSource.value?.roi_config &&
    !taskActive.value &&
    !starting.value,
)
const canStop = computed(
  () =>
    auth.isAdmin &&
    taskId.value &&
    ['queued', 'running'].includes(taskStatus.value) &&
    !stopping.value,
)
const activeTrackCount = computed(
  () => detections.value.filter((track) => !track.is_lost).length,
)
const lostTrackCount = computed(
  () => detections.value.filter((track) => track.is_lost).length,
)

function clearAlarmPlayback() {
  activeAlarmTrackIds.clear()
  stopAlarmSpeech()
}

async function toggleSound() {
  const enabled = await toggleAlarmSound()
  if (enabled && activeAlarmTrackIds.size) {
    startAlarmSpeech()
  }
}

watch(taskStatus, (value) => {
  if (terminalStatuses.has(value)) {
    clearInterval(statusTimer)
    statusTimer = null
    clearAlarmPlayback()
  }
})

async function loadSources() {
  loadingSources.value = true
  pageError.value = ''
  try {
    sources.value = await listAllVideoSources()
    const requested = Number(route.query.sourceId)
    const target =
      sources.value.find((item) => item.id === requested) ||
      sources.value.find((item) => item.id === selectedSourceId.value) ||
      sources.value[0]
    selectedSourceId.value = target?.id ?? null
    await resumeActiveTask()
  } catch (error) {
    pageError.value = getErrorMessage(error, '无法加载视频源')
  } finally {
    loadingSources.value = false
  }
}

async function resumeActiveTask() {
  if (auth.isAdmin || taskActive.value) return
  try {
    const data = await listDetectionTasks({ page: 1, page_size: 10 })
    const active = data.items.find((item) => busyStatuses.has(item.status))
    if (!active) return
    const ownedSource = sources.value.find(
      (item) => item.id === active.source_id,
    )
    if (!ownedSource) return
    selectedSourceId.value = ownedSource.id
    taskId.value = active.id
    taskStatus.value = active.status
    connectWebSocket(active.id)
    await loadStreamTicket(active.id)
    startStatusPolling()
  } catch (error) {
    pageError.value = getErrorMessage(error, '无法接入正在运行的检测任务')
  }
}

function selectSource(source) {
  if (taskActive.value) return
  selectedSourceId.value = source.id
  taskId.value = null
  taskStatus.value = ''
  taskError.value = ''
  streamUrl.value = ''
  detections.value = []
  alarmEvents.value = []
  seenAlarmKeys.clear()
  clearAlarmPlayback()
}

async function startTask() {
  if (!canStart.value) return
  void unlockAlarmSound()
  starting.value = true
  pageError.value = ''
  taskError.value = ''
  taskId.value = null
  taskStatus.value = ''
  detections.value = []
  alarmEvents.value = []
  seenAlarmKeys.clear()
  clearAlarmPlayback()
  streamUrl.value = ''
  try {
    const task = await startDetection({
      source_id: selectedSourceId.value,
    })
    taskId.value = task.id
    taskStatus.value = task.status
    connectWebSocket(task.id)
    await loadStreamTicket(task.id)
    startStatusPolling()
    ElMessage.success('检测任务已进入队列')
  } catch (error) {
    taskError.value = getErrorMessage(error, '启动检测任务失败')
  } finally {
    starting.value = false
  }
}

async function stopTask() {
  if (!canStop.value) return
  stopping.value = true
  try {
    const data = await stopDetection(taskId.value)
    taskStatus.value = data.status
    clearAlarmPlayback()
    ElMessage.info('停止请求已提交')
  } catch (error) {
    taskError.value = getErrorMessage(error, '停止检测任务失败')
  } finally {
    stopping.value = false
  }
}

async function loadStreamTicket(id, attempt = 0) {
  try {
    const data = await createStreamTicket(id)
    streamUrl.value = data.url
  } catch (error) {
    if (attempt < 3 && componentActive) {
      await new Promise((resolve) => window.setTimeout(resolve, 600))
      return loadStreamTicket(id, attempt + 1)
    }
    taskError.value = getErrorMessage(error, '无法建立视频流')
  }
}

function connectWebSocket(id) {
  closeSocket()
  const protocol = window.location.protocol === 'https:' ? 'wss' : 'ws'
  const url = `${protocol}://${window.location.host}/ws/detection/${id}`
  socketState.value = 'connecting'
  socket = new WebSocket(url)

  socket.onopen = () => {
    socket.send(
      JSON.stringify({
        type: 'auth',
        token: auth.token,
      }),
    )
  }

  socket.onmessage = (event) => {
    let message
    try {
      message = JSON.parse(event.data)
    } catch {
      return
    }
    if (message.type === 'auth_ok') {
      socketState.value = 'connected'
      reconnectAttempts = 0
      return
    }
    if (message.type === 'task_status') {
      taskStatus.value = message.data?.status || taskStatus.value
      taskError.value = message.data?.error_message || taskError.value
      return
    }
    if (message.type === 'detection_result') {
      const tracks = message.data?.tracks || []
      const frameIndex = message.data?.frame_index
      detections.value = tracks.map((track) => ({
        ...track,
        frame_index: frameIndex,
      }))
      const activeTrackIds = new Set(
        tracks
          .filter((track) => track.alarm_active)
          .map((track) => Number(track.track_id)),
      )
      const hadActiveAlarm = activeAlarmTrackIds.size > 0
      activeAlarmTrackIds.clear()
      activeTrackIds.forEach((trackId) => activeAlarmTrackIds.add(trackId))
      if (activeAlarmTrackIds.size && !hadActiveAlarm) {
        startAlarmSpeech()
      }
      if (!activeAlarmTrackIds.size) {
        stopAlarmSpeech({ immediate: false })
      }
      return
    }
    if (message.type === 'alarm') {
      const eventKey =
        message.data?.event_key ||
        message.data?.alarm_id ||
        `${message.data?.track_id}-${message.data?.alarm_time}`
      if (seenAlarmKeys.has(eventKey)) return
      seenAlarmKeys.add(eventKey)
      alarmEvents.value.unshift({
        ...message.data,
        received_at: message.timestamp,
      })
      if (alarmEvents.value.length > 30) alarmEvents.value.length = 30
      const trackId = Number(message.data?.track_id)
      const alreadyActive = activeAlarmTrackIds.has(trackId)
      if (Number.isFinite(trackId)) {
        activeAlarmTrackIds.add(trackId)
      }
      if (!alreadyActive) {
        startAlarmSpeech()
      }
      return
    }
    if (message.type === 'error') {
      taskError.value = message.data?.message || '检测任务发生错误'
    }
  }

  socket.onclose = () => {
    socketState.value = 'closed'
    clearAlarmPlayback()
    if (
      componentActive &&
      taskActive.value &&
      !terminalStatuses.has(taskStatus.value) &&
      reconnectAttempts < 5
    ) {
      reconnectAttempts += 1
      reconnectTimer = window.setTimeout(
        () => connectWebSocket(id),
        1500 * reconnectAttempts,
      )
    }
  }

  socket.onerror = () => {
    socketState.value = 'error'
  }
}

function closeSocket() {
  window.clearTimeout(reconnectTimer)
  if (socket) {
    socket.onclose = null
    socket.close()
    socket = null
  }
}

function startStatusPolling() {
  clearInterval(statusTimer)
  statusTimer = window.setInterval(async () => {
    if (!taskId.value || !componentActive) return
    try {
      const data = await getDetectionStatus(taskId.value)
      taskStatus.value = data.status
      taskError.value = data.error_message || ''
      if (!data.active && terminalStatuses.has(data.status)) {
        clearInterval(statusTimer)
      }
    } catch {
      // WebSocket remains the primary status source; polling is a fallback.
    }
  }, 2500)
}

onMounted(loadSources)

onBeforeUnmount(() => {
  componentActive = false
  closeSocket()
  clearInterval(statusTimer)
})
</script>

<template>
  <div class="page-shell monitoring-page">
    <PageHeader
      eyebrow="RTSP Live Operations"
      title="实时监控"
      :description="auth.isAdmin
        ? '从已登记的 RTSP 摄像头启动实时检测，集中查看标注画面、跟踪目标和进入电梯告警。'
        : '只读查看本人设备正在运行的检测任务、跟踪目标和实时告警。'"
    >
      <el-button :icon="Refresh" :loading="loadingSources" @click="loadSources">
        {{ auth.isAdmin ? '刷新视频源' : '刷新运行状态' }}
      </el-button>
      <RouterLink v-if="auth.isAdmin" to="/video-sources">
        <el-button :icon="VideoCamera">摄像头管理</el-button>
      </RouterLink>
    </PageHeader>

    <el-alert
      v-if="pageError"
      :title="pageError"
      type="error"
      show-icon
      :closable="false"
      class="monitor-alert"
    />
    <el-alert
      v-if="auth.isAdmin && !pageError"
      title="RTSP 摄像头需要先通过 MediaMTX 等流媒体服务发布，并在 ROI 配置中完成区域标定后才能开始实时监控。"
      type="info"
      show-icon
      :closable="false"
      class="monitor-alert"
    />
    <el-alert
      v-if="taskError"
      :title="taskError"
      type="warning"
      show-icon
      :closable="false"
      class="monitor-alert"
    />

    <section class="monitor-workspace">
      <aside class="source-rail panel">
        <div class="rail-heading">
          <div>
            <span>监控设备</span>
            <strong>{{ sources.length }}</strong>
          </div>
          <el-icon><Connection /></el-icon>
        </div>
        <div v-loading="loadingSources" class="source-list">
          <button
            v-for="source in sources"
            :key="source.id"
            type="button"
            class="source-row"
            :class="{ active: source.id === selectedSourceId }"
            :disabled="taskActive && source.id !== selectedSourceId"
            @click="selectSource(source)"
          >
            <span class="source-index mono">
              {{ String(source.id).padStart(2, '0') }}
            </span>
            <span class="source-copy">
              <strong>{{ source.name }}</strong>
              <small>
                {{ source.source_type === 'rtsp' ? 'RTSP' : '本地视频' }}
                · {{ source.location || source.elevator_name || '未填写位置' }}
              </small>
            </span>
            <span
              class="roi-mark"
              :class="{ configured: source.roi_config }"
              :title="source.roi_config ? 'ROI 已配置' : 'ROI 未配置'"
            >
              <el-icon><Aim /></el-icon>
            </span>
          </button>
          <div v-if="!sources.length && !loadingSources" class="empty-hint">
            尚未登记可用设备
          </div>
        </div>
      </aside>

      <section class="monitor-stage panel">
        <header class="stage-header">
          <div class="stage-title">
            <span class="stage-kicker">实时画面</span>
            <strong>{{ selectedSource?.name || '未选择视频源' }}</strong>
            <span v-if="selectedSource" class="caption">
              {{ selectedSourceMeta }}
            </span>
          </div>
          <div class="stage-actions">
            <el-button
              :icon="soundEnabled ? Bell : MuteNotification"
              :type="soundEnabled ? 'success' : 'info'"
              plain
              @click="toggleSound"
            >
              {{ soundEnabled ? '语音开' : '语音关' }}
            </el-button>
            <StatusPill v-if="taskStatus" :value="taskStatus" />
            <el-button
              v-if="auth.isAdmin && !taskActive"
              type="primary"
              :icon="VideoPlay"
              :disabled="!canStart"
              :loading="starting"
              @click="startTask"
            >
              开始监控
            </el-button>
            <el-button
              v-else-if="auth.isAdmin"
              type="danger"
              plain
              :icon="VideoPause"
              :disabled="!canStop"
              :loading="stopping"
              @click="stopTask"
            >
              停止监控
            </el-button>
          </div>
        </header>

        <div class="video-stage">
          <div class="video-canvas">
            <img
              v-if="streamUrl"
              :src="streamUrl"
              alt="检测后的电梯实时视频"
              class="mjpeg-frame"
            />
            <div v-else class="video-placeholder">
              <div class="door-outline" aria-hidden="true">
                <span />
                <span />
              </div>
              <template v-if="selectedSource">
                <strong>
                  {{
                    idleTitle
                  }}
                </strong>
                <p v-if="!auth.isAdmin">
                  管理员为你的设备启动监控后，点击“刷新运行状态”即可只读观看画面并接收告警。
                </p>
                <p v-else-if="!selectedSource.roi_config">
                  请先在 ROI 配置页面标记电梯轿厢区域。
                </p>
                <RouterLink
                  v-if="auth.isAdmin && !selectedSource.roi_config"
                  :to="{ path: '/roi', query: { sourceId: selectedSource.id } }"
                >
                  <el-button type="primary" plain :icon="Aim">配置 ROI</el-button>
                </RouterLink>
              </template>
              <strong v-else>选择左侧视频源</strong>
            </div>

          </div>
        </div>

        <div class="track-strip">
          <div class="track-strip-heading">
            <strong>当前跟踪目标</strong>
            <span>
              {{ activeTrackCount }} 跟踪
              <template v-if="lostTrackCount"> · {{ lostTrackCount }} 短暂丢失</template>
            </span>
          </div>
          <el-table :data="detections" size="small" max-height="180">
            <el-table-column prop="track_id" label="Track ID" width="92">
              <template #default="{ row }">
                <span class="mono">{{ formatTrackId(row.track_id) }}</span>
              </template>
            </el-table-column>
            <el-table-column label="类别" width="110">
              <template #default="{ row }">
                {{ formatClassName(row.class_name) }}
              </template>
            </el-table-column>
            <el-table-column label="置信度" width="100">
              <template #default="{ row }">
                {{ (Number(row.confidence) * 100).toFixed(1) }}%
              </template>
            </el-table-column>
            <el-table-column label="状态" width="105">
              <template #default="{ row }">
                <el-tag :type="row.is_lost ? 'info' : 'success'" size="small">
                  {{ row.is_lost ? '短暂丢失' : '跟踪中' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="检测框" min-width="180">
              <template #default="{ row }">
                <span class="mono track-box">
                  {{ Math.round(row.bbox.x1) }}, {{ Math.round(row.bbox.y1) }} /
                  {{ Math.round(row.bbox.x2) }}, {{ Math.round(row.bbox.y2) }}
                </span>
              </template>
            </el-table-column>
          </el-table>
          <div v-if="!detections.length" class="empty-hint compact">
            当前画面没有两轮车跟踪目标
          </div>
        </div>
      </section>

      <aside class="event-rail panel">
        <div class="rail-heading">
          <div>
            <span>实时告警</span>
            <strong>{{ alarmEvents.length }}</strong>
          </div>
          <el-icon><Warning /></el-icon>
        </div>
        <div class="event-list">
          <article
            v-for="event in alarmEvents"
            :key="event.event_key || `${event.alarm_id}-${event.received_at}`"
            class="event-item"
          >
            <div class="event-mark">
              <el-icon><Warning /></el-icon>
            </div>
            <div class="event-copy">
              <strong>{{ formatClassName(event.class_name) }}进入电梯</strong>
              <span class="mono">
                {{ formatTrackId(event.track_id) }} · {{ event.alarm_id }}
              </span>
              <small>{{ formatDateTime(event.alarm_time || event.received_at) }}</small>
            </div>
          </article>
          <div v-if="!alarmEvents.length" class="event-empty">
            <div class="event-empty-line" />
            <strong>暂无实时告警</strong>
            <span>确认违规后会在此处立即出现。</span>
          </div>
        </div>
        <div class="event-footer">
          <span class="socket-state" :class="socketState" />
          {{
            socketState === 'connected'
              ? 'WebSocket 已连接'
              : socketState === 'connecting'
                ? '正在连接'
                : socketState === 'error'
                  ? '连接异常'
                  : '等待任务'
          }}
        </div>
        <div v-if="selectedSource" class="device-card">
          <div class="device-card-title">
            <el-icon><VideoCamera /></el-icon>
            <span>当前监控设备</span>
          </div>
          <strong>{{ selectedSource.name }}</strong>
          <small>
            {{ selectedSource.location || selectedSource.elevator_name || '未填写安装位置' }}
          </small>
          <div class="device-card-state">
            <span :class="{ running: taskActive }" />
            {{ taskActive ? '流运行中' : selectedSource.enabled ? '等待启动' : '配置已停用' }}
          </div>
        </div>
      </aside>
    </section>
  </div>
</template>

<style scoped>
.monitor-alert {
  margin-bottom: 14px;
}

.monitor-workspace {
  display: grid;
  grid-template-columns: 220px minmax(0, 1fr) 286px;
  gap: 14px;
  align-items: stretch;
}

.source-rail,
.event-rail {
  display: flex;
  min-height: 0;
  flex-direction: column;
  overflow: hidden;
}

.rail-heading {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 17px 16px 14px;
  border-bottom: 1px solid var(--line-100);
}

.rail-heading > div {
  display: flex;
  align-items: baseline;
  gap: 8px;
}

.rail-heading span {
  color: var(--ink-600);
  font-size: 12px;
  font-weight: 600;
}

.rail-heading strong {
  color: var(--ink-900);
  font-family: var(--font-display);
  font-size: 18px;
  font-weight: 700;
}

.rail-heading > .el-icon {
  color: var(--ink-500);
}

.source-list {
  flex: 1;
  overflow-y: auto;
  padding: 8px;
}

.source-row {
  display: grid;
  width: 100%;
  grid-template-columns: 28px minmax(0, 1fr) 22px;
  gap: 9px;
  align-items: center;
  padding: 12px 9px;
  border: 1px solid transparent;
  border-radius: 6px;
  background: transparent;
  color: var(--ink-700);
  text-align: left;
  cursor: pointer;
}

.source-row:hover {
  background: var(--surface-100);
}

.source-row.active {
  border-color: #bfd0fa;
  background: var(--blue-100);
}

.source-row:disabled {
  cursor: not-allowed;
  opacity: 0.55;
}

.source-index {
  color: var(--ink-500);
  font-size: 10px;
}

.source-copy {
  display: flex;
  min-width: 0;
  flex-direction: column;
}

.source-copy strong {
  overflow: hidden;
  color: var(--ink-800);
  font-size: 12px;
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.source-copy small {
  margin-top: 4px;
  color: var(--ink-500);
  font-family: var(--font-data);
  font-size: 9px;
}

.roi-mark {
  color: #a7b2b7;
}

.roi-mark.configured {
  color: var(--teal-700);
}

.monitor-stage {
  display: flex;
  min-width: 0;
  flex-direction: column;
  padding: 16px;
}

.stage-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  margin-bottom: 13px;
}

.stage-title {
  display: flex;
  min-width: 0;
  align-items: baseline;
  gap: 10px;
}

.stage-kicker {
  color: var(--blue-700);
  font-size: 12px;
  font-weight: 600;
}

.stage-title strong {
  overflow: hidden;
  color: var(--ink-900);
  font-family: var(--font-display);
  font-size: 18px;
  font-weight: 700;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.stage-actions {
  display: flex;
  flex: 0 0 auto;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
}

.video-stage {
  min-width: 0;
}

.video-canvas {
  position: relative;
  min-height: 360px;
  overflow: hidden;
  border: 1px solid #2d3d46;
  border-radius: 5px;
  background:
    repeating-linear-gradient(
      90deg,
      transparent 0 79px,
      rgba(255, 255, 255, 0.025) 80px
    ),
    #0d171d;
}

.mjpeg-frame {
  display: block;
  width: 100%;
  height: 100%;
  min-height: 360px;
  object-fit: contain;
  background: #0a1115;
}

.video-placeholder {
  display: flex;
  min-height: 360px;
  align-items: center;
  justify-content: center;
  flex-direction: column;
  padding: 28px;
  color: #c7d3d8;
  text-align: center;
}

.door-outline {
  position: relative;
  width: 90px;
  height: 124px;
  margin-bottom: 24px;
  border: 1px solid rgba(255, 255, 255, 0.14);
  background: #111e25;
}

.door-outline::before {
  position: absolute;
  top: 7px;
  left: 50%;
  width: 1px;
  height: 18px;
  background: #d59b34;
  content: '';
}

.door-outline span {
  position: absolute;
  top: 34px;
  bottom: 8px;
  width: calc(50% - 8px);
  border: 1px solid rgba(255, 255, 255, 0.08);
}

.door-outline span:first-child {
  left: 8px;
}

.door-outline span:last-child {
  right: 8px;
}

.video-placeholder strong {
  font-family: var(--font-display);
  font-size: 18px;
  font-weight: 600;
}

.video-placeholder p {
  max-width: 340px;
  margin: 8px 0 17px;
  color: #7e919b;
  font-size: 12px;
  line-height: 1.7;
}

.track-strip {
  margin-top: 13px;
  border-top: 1px solid var(--line-100);
  padding-top: 13px;
}

.track-strip-heading {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 8px;
}

.track-strip-heading strong {
  color: var(--ink-800);
  font-size: 12px;
}

.track-strip-heading span {
  color: var(--ink-500);
  font-size: 10px;
}

.track-box {
  color: var(--ink-500);
  font-size: 10px;
}

.empty-hint.compact {
  padding: 20px;
}

.event-list {
  max-height: 500px;
  flex: 1;
  overflow-y: auto;
}

.event-item {
  display: grid;
  grid-template-columns: 30px minmax(0, 1fr);
  gap: 10px;
  padding: 14px 14px 14px 16px;
  border-bottom: 1px solid var(--line-100);
}

.event-mark {
  display: grid;
  width: 28px;
  height: 28px;
  place-items: center;
  border-radius: 5px;
  background: var(--orange-100);
  color: var(--orange-700);
}

.event-copy {
  display: flex;
  min-width: 0;
  flex-direction: column;
}

.event-copy strong {
  color: var(--ink-800);
  font-size: 12px;
  font-weight: 600;
}

.event-copy span,
.event-copy small {
  margin-top: 4px;
  color: var(--ink-500);
  font-size: 9px;
}

.event-empty {
  display: flex;
  align-items: center;
  flex-direction: column;
  padding: 52px 24px;
  text-align: center;
}

.event-empty-line {
  width: 30px;
  height: 2px;
  margin-bottom: 16px;
  background: var(--line-200);
}

.event-empty strong {
  color: var(--ink-700);
  font-size: 12px;
}

.event-empty span {
  margin-top: 7px;
  color: var(--ink-500);
  font-size: 10px;
  line-height: 1.6;
}

.event-footer {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 12px 15px;
  border-top: 1px solid var(--line-100);
  color: var(--ink-500);
  font-size: 10px;
}

.device-card {
  display: flex;
  flex-direction: column;
  margin: 0 12px 12px;
  padding: 14px;
  border: 1px solid var(--line-200);
  border-radius: 7px;
  background: var(--surface-50);
}

.device-card-title {
  display: flex;
  align-items: center;
  gap: 7px;
  color: var(--blue-700);
  font-size: 11px;
  font-weight: 600;
}

.device-card > strong {
  margin-top: 10px;
  overflow: hidden;
  color: var(--ink-900);
  font-size: 13px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.device-card > small {
  margin-top: 3px;
  color: var(--ink-500);
  font-size: 10px;
}

.device-card-state {
  display: flex;
  align-items: center;
  gap: 7px;
  margin-top: 12px;
  color: var(--ink-600);
  font-size: 11px;
}

.device-card-state > span {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: #8a989f;
}

.device-card-state > span.running {
  background: #3c9d88;
  box-shadow: 0 0 0 4px rgba(60, 157, 136, 0.12);
}

.socket-state {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: #8a989f;
}

.socket-state.connected {
  background: #3c9d88;
}

.socket-state.connecting {
  background: #d7a53a;
}

.socket-state.error {
  background: #c25b4f;
}

@media (max-width: 1380px) {
  .monitor-workspace {
    grid-template-columns: 200px minmax(0, 1fr);
  }

  .event-rail {
    grid-column: 1 / -1;
  }

  .event-list {
    display: grid;
    max-height: none;
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}

@media (max-width: 900px) {
  .monitor-workspace {
    grid-template-columns: 1fr;
  }

  .source-rail {
    min-height: auto;
  }

  .source-list {
    display: flex;
    gap: 8px;
    overflow-x: auto;
  }

  .source-row {
    min-width: 190px;
  }

  .event-rail {
    grid-column: auto;
  }

  .event-list {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 620px) {
  .stage-header {
    align-items: flex-start;
    flex-direction: column;
  }

  .stage-actions {
    width: 100%;
    justify-content: space-between;
  }

  .video-canvas,
  .mjpeg-frame,
  .video-placeholder {
    min-height: 250px;
  }

  .stage-kicker,
  .stage-title .caption {
    display: none;
  }
}
</style>

