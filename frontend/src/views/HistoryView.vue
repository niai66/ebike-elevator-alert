<script setup>
import { Refresh, VideoPause, View } from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { onBeforeUnmount, onMounted, reactive, ref } from 'vue'

import {
  getDetectionTask,
  listDetectionRecords,
  listDetectionTasks,
  stopDetection,
} from '../api/detection'
import { listAllVideoSources } from '../api/videos'
import PageHeader from '../components/PageHeader.vue'
import PaginationFooter from '../components/PaginationFooter.vue'
import StatusPill from '../components/StatusPill.vue'
import { useAuthStore } from '../stores/auth'
import { getErrorMessage } from '../utils/errors'
import { formatDateTime, formatTrackId } from '../utils/format'
import { statusLabel } from '../utils/status'

const loading = ref(false)
const auth = useAuthStore()
const rows = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const sources = ref([])
const filters = reactive({
  status: '',
  source_id: '',
})

const drawerVisible = ref(false)
const detailLoading = ref(false)
const taskDetail = ref(null)
const records = ref([])
const recordsTotal = ref(0)
const recordPage = ref(1)
const recordPageSize = ref(12)
const recordClass = ref('')
const recordTrack = ref('')
let refreshTimer
const activeStatuses = new Set(['pending', 'queued', 'running', 'stopping'])

function sourceName(sourceId) {
  return sources.value.find((item) => item.id === sourceId)?.name || `#${sourceId}`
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
    const data = await listDetectionTasks({
      page: page.value,
      page_size: pageSize.value,
      status: filters.status || undefined,
      source_id: filters.source_id || undefined,
    })
    rows.value = data.items
    total.value = data.total
  } catch (error) {
    ElMessage.error(getErrorMessage(error, '加载检测任务失败'))
  } finally {
    loading.value = false
  }
}

function applyFilters() {
  page.value = 1
  load()
}

function changePage(value) {
  page.value = value
  load()
}

async function refreshActiveTasks() {
  if (
    document.hidden ||
    !rows.value.some((item) => activeStatuses.has(item.status))
  ) {
    return
  }
  try {
    const data = await listDetectionTasks({
      page: page.value,
      page_size: pageSize.value,
      status: filters.status || undefined,
      source_id: filters.source_id || undefined,
    })
    rows.value = data.items
    total.value = data.total
    if (drawerVisible.value && taskDetail.value) {
      taskDetail.value = await getDetectionTask(taskDetail.value.id)
      if (activeStatuses.has(taskDetail.value.status)) await loadRecords()
    }
  } catch {
    // Keep the last successful snapshot; the next interval retries.
  }
}

async function stopTask(row) {
  try {
    await ElMessageBox.confirm(
      `确认停止检测任务“${row.task_name}”？`,
      '停止任务',
      { type: 'warning', confirmButtonText: '停止', cancelButtonText: '取消' },
    )
    await stopDetection(row.id)
    ElMessage.success('停止请求已提交')
    await load()
  } catch (error) {
    if (
      error === 'cancel' ||
      error === 'close' ||
      error?.message === 'cancel' ||
      error?.message === 'close'
    ) {
      return
    }
    ElMessage.error(getErrorMessage(error, '停止任务失败'))
  }
}

async function openTask(row) {
  drawerVisible.value = true
  detailLoading.value = true
  taskDetail.value = null
  records.value = []
  recordsTotal.value = 0
  recordPage.value = 1
  recordClass.value = ''
  recordTrack.value = ''
  try {
    taskDetail.value = await getDetectionTask(row.id)
    await loadRecords()
  } catch (error) {
    ElMessage.error(getErrorMessage(error, '加载任务详情失败'))
  } finally {
    detailLoading.value = false
  }
}

async function loadRecords() {
  if (!taskDetail.value) return
  const parsedTrackId = Number(recordTrack.value)
  try {
    const data = await listDetectionRecords(taskDetail.value.id, {
      page: recordPage.value,
      page_size: recordPageSize.value,
      class_name: recordClass.value || undefined,
      track_id:
        recordTrack.value && Number.isInteger(parsedTrackId) && parsedTrackId > 0
          ? parsedTrackId
          : undefined,
    })
    records.value = data.items
    recordsTotal.value = data.total
  } catch (error) {
    ElMessage.error(getErrorMessage(error, '加载检测记录失败'))
  }
}

function filterRecords() {
  recordPage.value = 1
  loadRecords()
}

function changeRecordPage(value) {
  recordPage.value = value
  loadRecords()
}

onMounted(() => {
  loadSources()
  load()
  refreshTimer = window.setInterval(refreshActiveTasks, 3000)
})
onBeforeUnmount(() => window.clearInterval(refreshTimer))
</script>

<template>
  <div class="page-shell">
    <PageHeader
      eyebrow="Detection Archive"
      title="历史记录"
      description="查询前台检测任务、运行结果和按策略抽样的目标记录。"
    >
      <el-button :icon="Refresh" :loading="loading" @click="load">
        刷新记录
      </el-button>
    </PageHeader>

    <section class="toolbar">
      <div class="filter-row">
        <el-select
          v-model="filters.status"
          placeholder="任务状态"
          clearable
          style="width: 140px"
          @change="applyFilters"
        >
          <el-option label="排队中" value="queued" />
          <el-option label="运行中" value="running" />
          <el-option label="已完成" value="completed" />
          <el-option label="失败" value="failed" />
          <el-option label="已停止" value="stopped" />
        </el-select>
        <el-select
          v-model="filters.source_id"
          placeholder="视频源"
          clearable
          filterable
          style="width: 220px"
          @change="applyFilters"
        >
          <el-option
            v-for="source in sources"
            :key="source.id"
            :label="source.name"
            :value="source.id"
          />
        </el-select>
      </div>
      <div class="caption">共 {{ total }} 个检测任务</div>
    </section>

    <section class="data-panel" v-loading="loading">
      <div class="table-wrap">
        <el-table :data="rows">
          <el-table-column prop="id" label="任务编号" width="100">
            <template #default="{ row }">
              <span class="mono">#{{ row.id }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="task_name" label="任务名称" min-width="180" />
          <el-table-column label="视频源" min-width="160">
            <template #default="{ row }">{{ sourceName(row.source_id) }}</template>
          </el-table-column>
          <el-table-column label="状态" width="96">
            <template #default="{ row }">
              <StatusPill :value="row.status" />
            </template>
          </el-table-column>
          <el-table-column label="进度" width="120">
            <template #default="{ row }">
              <el-progress
                :percentage="row.progress"
                :stroke-width="6"
                :show-text="false"
                :status="row.status === 'failed' ? 'exception' : undefined"
              />
              <span class="progress-caption mono">{{ row.progress }}%</span>
            </template>
          </el-table-column>
          <el-table-column label="处理帧" width="100">
            <template #default="{ row }">
              <span class="mono">{{ row.processed_frames }}</span>
            </template>
          </el-table-column>
          <el-table-column label="创建时间" min-width="170">
            <template #default="{ row }">
              {{ formatDateTime(row.created_at) }}
            </template>
          </el-table-column>
          <el-table-column label="操作" width="150" fixed="right">
            <template #default="{ row }">
              <el-button text :icon="View" @click="openTask(row)">
                详情
              </el-button>
              <el-button
                v-if="auth.isAdmin && activeStatuses.has(row.status)"
                text
                type="danger"
                :icon="VideoPause"
                title="停止任务"
                @click="stopTask(row)"
              />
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
      title="检测任务详情"
      size="min(760px, 96vw)"
      destroy-on-close
    >
      <div v-loading="detailLoading" class="task-detail">
        <template v-if="taskDetail">
          <div class="detail-heading">
            <div>
              <span>DETECTION TASK</span>
              <h2>#{{ taskDetail.id }} · {{ taskDetail.task_name }}</h2>
            </div>
            <StatusPill :value="taskDetail.status" />
          </div>

          <dl class="task-grid">
            <div>
              <dt>视频源</dt>
              <dd>{{ sourceName(taskDetail.source_id) }}</dd>
            </div>
            <div>
              <dt>处理进度</dt>
              <dd class="mono">{{ taskDetail.progress }}%</dd>
            </div>
            <div>
              <dt>处理帧数</dt>
              <dd class="mono">{{ taskDetail.processed_frames }}</dd>
            </div>
            <div>
              <dt>总帧数</dt>
              <dd class="mono">{{ taskDetail.total_frames ?? '—' }}</dd>
            </div>
            <div>
              <dt>开始时间</dt>
              <dd>{{ formatDateTime(taskDetail.start_time) }}</dd>
            </div>
            <div>
              <dt>结束时间</dt>
              <dd>{{ formatDateTime(taskDetail.end_time) }}</dd>
            </div>
            <div class="wide">
              <dt>配置快照</dt>
              <dd class="config-snapshot">
                <span>置信度 {{ taskDetail.config_snapshot?.confidence ?? '—' }}</span>
                <span>IoU {{ taskDetail.config_snapshot?.iou ?? '—' }}</span>
                <span>抽帧 {{ taskDetail.config_snapshot?.frame_interval ?? '—' }}</span>
                <span>
                  连续帧 {{ taskDetail.config_snapshot?.entry_frames ?? '—' }}
                </span>
                <span>
                  记录抽样 {{ taskDetail.config_snapshot?.detection_record_interval ?? '—' }} 帧
                </span>
                <span>
                  告警阈值 {{ taskDetail.config_snapshot?.alarm_confidence_threshold ?? '—' }}
                </span>
              </dd>
            </div>
            <div v-if="taskDetail.error_message" class="wide">
              <dt>错误信息</dt>
              <dd class="danger-text">{{ taskDetail.error_message }}</dd>
            </div>
          </dl>

          <section class="records-section">
            <div class="records-heading">
              <div>
                <h3>车辆目标抽样记录</h3>
                <span>共 {{ recordsTotal }} 条</span>
              </div>
              <div class="record-filters">
                <el-input
                  v-model="recordClass"
                  placeholder="类别"
                  clearable
                  style="width: 130px"
                  @keyup.enter="filterRecords"
                />
                <el-input
                  v-model="recordTrack"
                  placeholder="Track ID"
                  clearable
                  style="width: 120px"
                  @keyup.enter="filterRecords"
                />
                <el-button @click="filterRecords">筛选</el-button>
              </div>
            </div>

            <el-table :data="records" size="small" max-height="380">
              <el-table-column prop="frame_index" label="帧" width="72">
                <template #default="{ row }">
                  <span class="mono">{{ row.frame_index }}</span>
                </template>
              </el-table-column>
              <el-table-column label="视频时间" width="100">
                <template #default="{ row }">
                  <span class="mono">
                    {{ (Number(row.video_time_ms) / 1000).toFixed(2) }}s
                  </span>
                </template>
              </el-table-column>
              <el-table-column prop="track_id" label="Track" width="82">
                <template #default="{ row }">
                  <span class="mono">{{ formatTrackId(row.track_id) }}</span>
                </template>
              </el-table-column>
              <el-table-column prop="class_name" label="类别" width="105" />
              <el-table-column label="置信度" width="88">
                <template #default="{ row }">
                  {{ (Number(row.confidence) * 100).toFixed(1) }}%
                </template>
              </el-table-column>
              <el-table-column label="ROI" width="72">
                <template #default="{ row }">
                  <el-tag :type="row.in_roi ? 'success' : 'info'" size="small">
                    {{ row.in_roi ? '是' : '否' }}
                  </el-tag>
                </template>
              </el-table-column>
              <el-table-column label="状态" width="92">
                <template #default="{ row }">
                  {{ row.violation_state ? statusLabel(row.violation_state) : '—' }}
                </template>
              </el-table-column>
            </el-table>
            <PaginationFooter
              :page="recordPage"
              :page-size="recordPageSize"
              :total="recordsTotal"
              @update:page="changeRecordPage"
            />
          </section>
        </template>
      </div>
    </el-drawer>
  </div>
</template>

<style scoped>
.progress-caption {
  display: block;
  margin-top: 3px;
  color: var(--ink-500);
  font-size: 9px;
}

.detail-heading {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 18px;
}

.detail-heading span {
  color: var(--teal-700);
  font-family: var(--font-data);
  font-size: 9px;
  font-weight: 700;
  letter-spacing: 0.12em;
}

.detail-heading h2 {
  margin: 5px 0 0;
  color: var(--ink-900);
  font-family: var(--font-display);
  font-size: 21px;
  font-weight: 650;
}

.task-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0 22px;
  margin: 19px 0;
}

.task-grid div {
  min-width: 0;
  padding: 10px 0;
  border-bottom: 1px solid var(--line-100);
}

.task-grid .wide {
  grid-column: 1 / -1;
}

.task-grid dt {
  margin-bottom: 4px;
  color: var(--ink-500);
  font-size: 10px;
}

.task-grid dd {
  margin: 0;
  color: var(--ink-800);
  font-size: 12px;
}

.config-snapshot {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 18px;
}

.config-snapshot span {
  color: var(--ink-600);
  font-family: var(--font-data);
  font-size: 10px;
}

.records-section {
  margin-top: 18px;
  padding-top: 18px;
  border-top: 1px solid var(--line-100);
}

.records-heading {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 12px;
}

.records-heading h3 {
  margin: 0;
  color: var(--ink-900);
  font-family: var(--font-display);
  font-size: 15px;
}

.records-heading > div:first-child span {
  color: var(--ink-500);
  font-size: 10px;
}

.record-filters {
  display: flex;
  gap: 7px;
}

@media (max-width: 700px) {
  .task-grid {
    grid-template-columns: 1fr;
  }

  .task-grid .wide {
    grid-column: 1;
  }

  .records-heading,
  .record-filters {
    align-items: stretch;
    flex-direction: column;
  }
}
</style>

