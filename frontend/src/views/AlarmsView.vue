<script setup>
import { Check, Plus, Refresh, View } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'

import {
  getAlarmDetail,
  getAlarmImageBlob,
  listAlarms,
  updateAlarmStatus,
} from '../api/alarms'
import { listAllVideoSources } from '../api/videos'
import PageHeader from '../components/PageHeader.vue'
import PaginationFooter from '../components/PaginationFooter.vue'
import StatusPill from '../components/StatusPill.vue'
import { getErrorMessage } from '../utils/errors'
import {
  formatDuration,
  formatClassName,
  formatDateTime,
  formatTrackId,
  toUtcQueryString,
} from '../utils/format'
import { statusLabel } from '../utils/status'

const loading = ref(false)
const router = useRouter()
const rows = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const sources = ref([])
const thumbnails = reactive(new Map())
const thumbnailStates = reactive(new Map())
let thumbnailGeneration = 0
const dateRange = ref([])
const filters = reactive({
  status: '',
  source_id: '',
})

const drawerVisible = ref(false)
const detailLoading = ref(false)
const detail = ref(null)
const imageUrl = ref('')
const savingStatus = ref(false)
const statusForm = reactive({
  status: 'processed',
  remark: '',
})

const alarmValueLabels = {
  provisional: '暂定告警',
  effective: '有效告警',
  revoked: '已撤销',
  pending: '待处理',
  in_progress: '处理中',
  processed: '已处理',
  ignored: '已忽略',
}

function alarmValueLabel(value) {
  return alarmValueLabels[value] || statusLabel(value)
}

function alarmTypeLabel(value) {
  if (value === 'e_bike_enter_elevator') return '电瓶车进入电梯轿厢'
  return value || '进入电梯告警'
}

function alarmStatusLabel(value) {
  if (value === 'ignored') return '误报 / 已忽略'
  return alarmValueLabel(value)
}

function alarmLocation(alarm) {
  return [alarm.building_name_snapshot, alarm.elevator_name_snapshot]
    .filter(Boolean)
    .join(' · ') ||
    sourceName(alarm.source_id, alarm.source_name_snapshot)
}

function streamTime(value) {
  if (value === null || value === undefined) return '—'
  return formatDuration(Number(value) / 1000)
}

function alarmLogTitle(item) {
  if (item.action === 'provisional_created') return '系统生成暂定告警'
  if (item.action === 'became_effective') return '告警正式生效'
  if (item.action === 'revoked') return '暂定告警已撤销'
  if (item.action === 'status_changed') {
    return `${alarmValueLabel(item.old_value)} → ${alarmValueLabel(item.new_value)}`
  }
  return '系统记录'
}

function alarmLogDescription(item) {
  if (item.action === 'provisional_created') {
    return '连续帧确认发现进入行为，进入生效观察期，暂未对外推送。'
  }
  if (item.action === 'became_effective') {
    return item.detail?.reason || '目标继续停留并通过观察期，告警已进入推送和处理流程。'
  }
  if (item.action === 'revoked') {
    return item.detail?.reason || '目标在观察期内退出，暂定告警已自动撤销。'
  }
  if (item.action === 'status_changed') {
    return item.detail?.remark || '处理状态已更新。'
  }
  return '系统自动记录。'
}

function sourceName(sourceId, snapshotName) {
  return (
    snapshotName ||
    sources.value.find((item) => item.id === sourceId)?.name ||
    `视频源 ${sourceId}`
  )
}

function dateBoundary(value, endOfDay = false) {
  if (!value) return undefined
  return toUtcQueryString(`${value}T${endOfDay ? '23:59:59' : '00:00:00'}`)
}

async function loadSources() {
  try {
    sources.value = await listAllVideoSources()
  } catch {
    sources.value = []
  }
}

async function load() {
  loading.value = true
  try {
    const data = await listAlarms({
      page: page.value,
      page_size: pageSize.value,
      status: filters.status || undefined,
      source_id: filters.source_id || undefined,
      start_time: dateBoundary(dateRange.value?.[0]),
      end_time: dateBoundary(dateRange.value?.[1], true),
    })
    rows.value = data.items
    total.value = data.total
    void loadThumbnails(data.items)
  } catch (error) {
    ElMessage.error(getErrorMessage(error, '加载告警失败'))
  } finally {
    loading.value = false
  }
}

function clearThumbnails() {
  thumbnailGeneration += 1
  for (const url of thumbnails.values()) URL.revokeObjectURL(url)
  thumbnails.clear()
  thumbnailStates.clear()
}

async function loadThumbnails(items) {
  clearThumbnails()
  const generation = thumbnailGeneration
  await Promise.all(
    items
      .filter((item) => item.image_path)
      .map(async (item) => {
        thumbnailStates.set(item.id, 'loading')
        try {
          const blob = await getAlarmImageBlob(item.id)
          if (generation !== thumbnailGeneration) return
          thumbnails.set(item.id, URL.createObjectURL(blob))
          thumbnailStates.set(item.id, 'ready')
        } catch {
          if (generation === thumbnailGeneration) {
            thumbnailStates.set(item.id, 'error')
          }
        }
      }),
  )
}

function applyFilters() {
  page.value = 1
  load()
}

function changePage(value) {
  page.value = value
  load()
}

function revokeImage() {
  if (imageUrl.value) URL.revokeObjectURL(imageUrl.value)
  imageUrl.value = ''
}

async function openDetail(row) {
  drawerVisible.value = true
  detailLoading.value = true
  detail.value = null
  revokeImage()
  try {
    const data = await getAlarmDetail(row.id)
    detail.value = data
    statusForm.status =
      ['processed', 'ignored'].includes(data.alarm.status)
        ? data.alarm.status
        : 'processed'
    statusForm.remark = ''
    if (data.alarm.image_path) {
      try {
        const blob = await getAlarmImageBlob(row.id)
        imageUrl.value = URL.createObjectURL(blob)
      } catch {
        imageUrl.value = ''
      }
    }
  } catch (error) {
    ElMessage.error(getErrorMessage(error, '加载告警详情失败'))
  } finally {
    detailLoading.value = false
  }
}

async function saveStatus() {
  if (!detail.value) return
  if (
    statusForm.status === 'ignored' &&
    !statusForm.remark.trim()
  ) {
    ElMessage.warning('标记为误报并忽略时，请填写核查说明或误报原因')
    return
  }
  savingStatus.value = true
  try {
    await updateAlarmStatus(detail.value.alarm.id, {
      status: statusForm.status,
      remark: statusForm.remark || null,
    })
    ElMessage.success('告警处理状态已更新')
    await load()
    await openDetail({ id: detail.value.alarm.id })
  } catch (error) {
    ElMessage.error(getErrorMessage(error, '更新告警状态失败'))
  } finally {
    savingStatus.value = false
  }
}

function createWorkOrderFromAlarm() {
  if (!detail.value) return
  drawerVisible.value = false
  router.push({
    name: 'work-orders',
    query: { alarmId: detail.value.alarm.id },
  })
}

onMounted(() => {
  loadSources()
  load()
})
onBeforeUnmount(() => {
  revokeImage()
  clearThumbnails()
})
</script>

<template>
  <div class="page-shell">
    <PageHeader
      eyebrow="Alarm Response"
      title="告警管理"
      description="只展示通过进入确认并正式生效的告警；核查证据后完成处置，并保留操作人和处理记录。"
    >
      <el-button :icon="Refresh" :loading="loading" @click="load">
        刷新告警
      </el-button>
    </PageHeader>

    <section class="toolbar">
      <div class="filter-row">
        <el-select
          v-model="filters.status"
          placeholder="处置状态"
          clearable
          style="width: 140px"
          @change="applyFilters"
        >
          <el-option label="待处理" value="pending" />
          <el-option label="处理中" value="in_progress" />
          <el-option label="已处理" value="processed" />
          <el-option label="误报 / 已忽略" value="ignored" />
        </el-select>
        <el-select
          v-model="filters.source_id"
          placeholder="监控点位"
          clearable
          filterable
          style="width: 210px"
          @change="applyFilters"
        >
          <el-option
            v-for="source in sources"
            :key="source.id"
            :label="source.name"
            :value="source.id"
          />
        </el-select>
        <el-date-picker
          v-model="dateRange"
          type="daterange"
          format="YYYY-MM-DD"
          value-format="YYYY-MM-DD"
          range-separator="至"
          start-placeholder="开始日期"
          end-placeholder="结束日期"
          style="width: 280px"
          @change="applyFilters"
        />
      </div>
      <div class="caption">共 {{ total }} 条告警</div>
    </section>

    <section class="data-panel" v-loading="loading">
      <div class="table-wrap">
        <el-table :data="rows">
          <el-table-column label="告警时间" min-width="175">
            <template #default="{ row }">
              <div class="time-cell">
                <strong>{{ formatDateTime(row.alarm_time) }}</strong>
                <span class="mono">告警 #{{ row.id }}</span>
              </div>
            </template>
          </el-table-column>
          <el-table-column label="告警位置" min-width="190">
            <template #default="{ row }">
              <div class="event-cell">
                <strong>{{ alarmLocation(row) }}</strong>
                <span>{{ sourceName(row.source_id, row.source_name_snapshot) }}</span>
              </div>
            </template>
          </el-table-column>
          <el-table-column label="告警类型" min-width="180">
            <template #default="{ row }">
              {{ alarmTypeLabel(row.alarm_type) }}
            </template>
          </el-table-column>
          <el-table-column label="现场截图" width="142">
            <template #default="{ row }">
              <button
                v-if="thumbnails.get(row.id)"
                type="button"
                class="alarm-thumb"
                title="查看告警详情"
                @click="openDetail(row)"
              >
                <img :src="thumbnails.get(row.id)" alt="告警现场截图缩略图" />
              </button>
              <span
                v-else
                class="thumb-placeholder"
                :class="{ error: thumbnailStates.get(row.id) === 'error' }"
              >
                {{
                  !row.image_path
                    ? '无截图'
                    : thumbnailStates.get(row.id) === 'error'
                      ? '截图不可用'
                      : '加载中'
                }}
              </span>
            </template>
          </el-table-column>
          <el-table-column label="处置状态" width="132">
            <template #default="{ row }">
              <StatusPill :value="row.status" :label="alarmStatusLabel(row.status)" />
            </template>
          </el-table-column>
          <el-table-column label="处理信息" min-width="170">
            <template #default="{ row }">
              <div v-if="row.handler_name" class="time-cell">
                <strong>{{ row.handler_name }}</strong>
                <span>{{ formatDateTime(row.handled_time) }}</span>
              </div>
              <span v-else class="caption">—</span>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="112" fixed="right">
            <template #default="{ row }">
              <el-button text :icon="View" @click="openDetail(row)">
                查看
              </el-button>
            </template>
          </el-table-column>
        </el-table>
      </div>
      <div class="pagination-wrap">
        <PaginationFooter
          :page="page"
          :page-size="pageSize"
          :total="total"
          @update:page="changePage"
        />
      </div>
    </section>

    <el-drawer
      v-model="drawerVisible"
      title="告警详情"
      size="min(580px, 94vw)"
      destroy-on-close
    >
      <div v-loading="detailLoading" class="alarm-detail">
        <template v-if="detail">
          <div class="detail-heading">
            <div>
              <span class="detail-kicker">告警详情</span>
              <h2>
                告警 {{ detail.alarm.id }} ·
                {{ formatClassName(detail.alarm.class_name) }}
              </h2>
            </div>
            <StatusPill
              :value="detail.alarm.status"
              :label="alarmStatusLabel(detail.alarm.status)"
            />
          </div>

          <div class="alarm-shot">
            <img v-if="imageUrl" :src="imageUrl" alt="违规现场截图" />
            <div v-else class="shot-empty">该告警没有可读取的现场截图</div>
          </div>

          <dl class="detail-grid">
            <div>
              <dt>监控点位</dt>
              <dd>
                {{ sourceName(detail.alarm.source_id, detail.alarm.source_name_snapshot) }}
              </dd>
            </div>
            <div v-if="detail.alarm.device_name_snapshot">
              <dt>设备</dt>
              <dd>{{ detail.alarm.device_name_snapshot }}</dd>
            </div>
            <div v-if="detail.alarm.elevator_name_snapshot">
              <dt>电梯</dt>
              <dd>{{ detail.alarm.elevator_name_snapshot }}</dd>
            </div>
            <div>
              <dt>告警事件</dt>
              <dd>{{ alarmTypeLabel(detail.alarm.alarm_type) }}</dd>
            </div>
            <div>
              <dt>确认时间</dt>
              <dd>{{ formatDateTime(detail.alarm.alarm_time) }}</dd>
            </div>
            <div>
              <dt>目标类别</dt>
              <dd>{{ formatClassName(detail.alarm.class_name) }}</dd>
            </div>
            <div>
              <dt>目标检测置信度</dt>
              <dd>{{ (Number(detail.alarm.confidence) * 100).toFixed(1) }}%</dd>
            </div>
          </dl>

          <el-alert
            title="“目标检测置信度”是模型识别电瓶车类别的分数，不代表违规概率；是否告警由门线、ROI 和连续帧状态机共同决定。"
            type="info"
            show-icon
            :closable="false"
            class="semantic-note"
          />

          <section
            v-if="detail.entry_event"
            class="evidence-section"
          >
            <h3>进入判定过程</h3>
            <div class="evidence-grid">
              <div>
                <span>首次进入画面</span>
                <strong>{{ streamTime(detail.entry_event.first_video_time_ms) }}</strong>
              </div>
              <div>
                <span>连续帧确认</span>
                <strong>{{ streamTime(detail.entry_event.confirmed_video_time_ms) }}</strong>
              </div>
              <div>
                <span>稳定告警生效</span>
                <strong>{{ streamTime(detail.entry_event.effective_video_time_ms) }}</strong>
              </div>
              <div>
                <span>检测任务内轨迹</span>
                <strong class="mono">
                  {{ detail.entry_event.track_ids.map(formatTrackId).join('、') }}
                </strong>
              </div>
            </div>
            <p>
              以上为检测任务内的时间位置。轨迹 ID 只在当前检测任务中有效，跨任务出现相同的 V-1 不代表是同一条轨迹或重复告警。
            </p>
          </section>

          <el-button
            type="primary"
            plain
            :icon="Plus"
            :disabled="!['pending', 'in_progress'].includes(detail.alarm.status)"
            style="margin-bottom: 18px"
            @click="createWorkOrderFromAlarm"
          >
            为该告警创建物业工单
          </el-button>

          <section class="handle-section">
            <h3>处理告警</h3>
            <el-form label-position="top">
              <el-form-item label="处理结果">
                <el-radio-group v-model="statusForm.status">
                  <el-radio-button value="processed">已处理</el-radio-button>
                  <el-radio-button value="ignored">标记误报并忽略</el-radio-button>
                </el-radio-group>
              </el-form-item>
              <el-form-item label="处理备注">
                <el-input
                  v-model="statusForm.remark"
                  type="textarea"
                  :rows="3"
                  maxlength="500"
                  show-word-limit
                  :placeholder="statusForm.status === 'ignored' ? '必填：说明误报原因或现场核查结果' : '记录现场核查结果'"
                />
              </el-form-item>
              <el-button
                type="primary"
                :icon="Check"
                :loading="savingStatus"
                @click="saveStatus"
              >
                保存处理状态
              </el-button>
            </el-form>
          </section>

          <section class="history-section">
            <h3>处理与系统记录</h3>
            <el-timeline v-if="detail.handle_records.length">
              <el-timeline-item
                v-for="item in detail.handle_records"
                :key="item.id"
                :timestamp="formatDateTime(item.created_at)"
                placement="top"
              >
                <div class="timeline-content">
                  <strong>{{ alarmLogTitle(item) }}</strong>
                  <span v-if="item.user_id" class="timeline-operator">
                    操作人：{{ item.operator_name || `用户 #${item.user_id}` }}
                  </span>
                  <p>{{ alarmLogDescription(item) }}</p>
                </div>
              </el-timeline-item>
            </el-timeline>
            <div v-else class="empty-hint">暂无处理记录</div>
          </section>
        </template>
      </div>
    </el-drawer>
  </div>
</template>

<style scoped>
.alarm-detail {
  min-height: 360px;
}

.event-cell {
  display: flex;
  min-width: 0;
  flex-direction: column;
}

.time-cell {
  display: flex;
  min-width: 0;
  flex-direction: column;
}

.time-cell strong {
  color: var(--ink-800);
  font-size: 12px;
  font-weight: 600;
}

.time-cell span {
  margin-top: 3px;
  color: var(--ink-500);
  font-size: 10px;
}

.alarm-thumb {
  display: block;
  width: 104px;
  height: 58px;
  overflow: hidden;
  padding: 0;
  border: 1px solid var(--line-200);
  border-radius: 5px;
  background: #111b21;
  cursor: pointer;
}

.alarm-thumb:hover {
  border-color: var(--blue-600);
}

.alarm-thumb img {
  display: block;
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.thumb-placeholder {
  display: grid;
  width: 104px;
  height: 58px;
  place-items: center;
  border: 1px dashed var(--line-200);
  border-radius: 5px;
  color: var(--ink-500);
  font-size: 10px;
}

.thumb-placeholder.error {
  color: var(--red-600);
}

.event-cell strong {
  overflow: hidden;
  color: var(--ink-800);
  font-size: 12px;
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.event-cell span {
  margin-top: 3px;
  overflow: hidden;
  color: var(--ink-500);
  font-size: 10px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.detail-heading {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 20px;
  margin-bottom: 18px;
}

.detail-kicker {
  color: var(--blue-700);
  font-size: 12px;
  font-weight: 600;
}

.detail-heading h2 {
  margin: 5px 0 0;
  color: var(--ink-900);
  font-family: var(--font-display);
  font-size: 22px;
  font-weight: 700;
}

.alarm-shot {
  overflow: hidden;
  min-height: 220px;
  border: 1px solid #2a3b44;
  border-radius: 6px;
  background: #101a21;
}

.alarm-shot img {
  display: block;
  width: 100%;
  max-height: 360px;
  object-fit: contain;
}

.shot-empty {
  display: grid;
  min-height: 220px;
  place-items: center;
  color: #78909b;
  font-size: 11px;
}

.detail-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0 24px;
  margin: 18px 0;
}

.detail-grid div {
  min-width: 0;
  padding: 11px 0;
  border-bottom: 1px solid var(--line-100);
}

.detail-grid .wide {
  grid-column: 1 / -1;
}

.detail-grid dt {
  margin-bottom: 4px;
  color: var(--ink-500);
  font-size: 11px;
}

.detail-grid dd {
  margin: 0;
  color: var(--ink-800);
  font-size: 12px;
}

.semantic-note {
  margin-bottom: 18px;
}

.evidence-section {
  margin-bottom: 20px;
  padding: 16px;
  border: 1px solid var(--line-100);
  border-radius: 6px;
  background: var(--surface-50);
}

.evidence-section h3 {
  margin: 0 0 12px;
  color: var(--ink-900);
  font-family: var(--font-display);
  font-size: 14px;
}

.evidence-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}

.evidence-grid > div {
  display: flex;
  min-width: 0;
  flex-direction: column;
  padding: 10px;
  border: 1px solid var(--line-100);
  border-radius: 5px;
  background: var(--panel);
}

.evidence-grid span {
  color: var(--ink-500);
  font-size: 10px;
}

.evidence-grid strong {
  margin-top: 5px;
  color: var(--ink-800);
  font-size: 12px;
}

.evidence-section > p {
  margin: 11px 0 0;
  color: var(--ink-500);
  font-size: 10px;
  line-height: 1.6;
}

.detail-key {
  overflow-wrap: anywhere;
  font-size: 10px;
}

.handle-section,
.history-section {
  padding-top: 18px;
  border-top: 1px solid var(--line-100);
}

.handle-section h3,
.history-section h3 {
  margin: 0 0 14px;
  color: var(--ink-900);
  font-family: var(--font-display);
  font-size: 15px;
}

.history-section {
  margin-top: 20px;
}

.timeline-content {
  padding: 10px 12px;
  border: 1px solid var(--line-100);
  border-radius: 6px;
  background: var(--surface-50);
}

.timeline-content strong {
  color: var(--ink-700);
  font-size: 11px;
}

.timeline-operator {
  display: block;
  margin-top: 4px;
  color: var(--blue-700);
  font-size: 10px;
  font-weight: 600;
}

.timeline-content p {
  margin: 5px 0 0;
  color: var(--ink-500);
  font-size: 11px;
  line-height: 1.5;
}
</style>

