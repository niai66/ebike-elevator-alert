<script setup>
import { Check, Refresh, View } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { onBeforeUnmount, onMounted, reactive, ref } from 'vue'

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
  formatDateTime,
  formatTrackId,
  toUtcQueryString,
} from '../utils/format'

const loading = ref(false)
const rows = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const sources = ref([])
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
    const data = await listAlarms({
      page: page.value,
      page_size: pageSize.value,
      status: filters.status || undefined,
      source_id: filters.source_id || undefined,
      start_time: toUtcQueryString(dateRange.value?.[0]),
      end_time: toUtcQueryString(dateRange.value?.[1]),
    })
    rows.value = data.items
    total.value = data.total
  } catch (error) {
    ElMessage.error(getErrorMessage(error, '加载告警失败'))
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

onMounted(() => {
  loadSources()
  load()
})
onBeforeUnmount(revokeImage)
</script>

<template>
  <div class="page-shell">
    <PageHeader
      eyebrow="Alarm Response"
      title="告警管理"
      description="核查违规截图、更新处理状态，并保留每次状态变化的处理记录。"
    >
      <el-button :icon="Refresh" :loading="loading" @click="load">
        刷新告警
      </el-button>
    </PageHeader>

    <section class="toolbar">
      <div class="filter-row">
        <el-select
          v-model="filters.status"
          placeholder="处理状态"
          clearable
          style="width: 140px"
          @change="applyFilters"
        >
          <el-option label="待处理" value="pending" />
          <el-option label="已处理" value="processed" />
          <el-option label="已忽略" value="ignored" />
        </el-select>
        <el-select
          v-model="filters.source_id"
          placeholder="视频源"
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
          type="datetimerange"
          range-separator="至"
          start-placeholder="开始时间"
          end-placeholder="结束时间"
          value-format="YYYY-MM-DDTHH:mm:ss"
          style="width: 340px"
          @change="applyFilters"
        />
      </div>
      <div class="caption">共 {{ total }} 条告警</div>
    </section>

    <section class="data-panel" v-loading="loading">
      <div class="table-wrap">
        <el-table :data="rows">
          <el-table-column prop="id" label="告警编号" width="100">
            <template #default="{ row }">
              <span class="mono">#{{ row.id }}</span>
            </template>
          </el-table-column>
          <el-table-column label="视频源" min-width="170">
            <template #default="{ row }">{{ sourceName(row.source_id) }}</template>
          </el-table-column>
          <el-table-column prop="class_name" label="目标类别" width="110" />
          <el-table-column label="跟踪 ID" width="100">
            <template #default="{ row }">
              <span class="mono">{{ formatTrackId(row.track_id) }}</span>
            </template>
          </el-table-column>
          <el-table-column label="置信度" width="96">
            <template #default="{ row }">
              {{ (Number(row.confidence) * 100).toFixed(1) }}%
            </template>
          </el-table-column>
          <el-table-column label="告警时间" min-width="170">
            <template #default="{ row }">
              {{ formatDateTime(row.alarm_time) }}
            </template>
          </el-table-column>
          <el-table-column label="状态" width="96">
            <template #default="{ row }">
              <StatusPill :value="row.status" />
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
              <span class="detail-kicker">ALARM EVENT</span>
              <h2>#{{ detail.alarm.id }} · {{ detail.alarm.class_name }}</h2>
            </div>
            <StatusPill :value="detail.alarm.status" />
          </div>

          <div class="alarm-shot">
            <img v-if="imageUrl" :src="imageUrl" alt="违规现场截图" />
            <div v-else class="shot-empty">该告警没有可读取的现场截图</div>
          </div>

          <dl class="detail-grid">
            <div>
              <dt>视频源</dt>
              <dd>{{ sourceName(detail.alarm.source_id) }}</dd>
            </div>
            <div>
              <dt>跟踪 ID</dt>
              <dd class="mono">{{ formatTrackId(detail.alarm.track_id) }}</dd>
            </div>
            <div>
              <dt>置信度</dt>
              <dd>{{ (Number(detail.alarm.confidence) * 100).toFixed(1) }}%</dd>
            </div>
            <div>
              <dt>告警时间</dt>
              <dd>{{ formatDateTime(detail.alarm.alarm_time) }}</dd>
            </div>
            <div class="wide">
              <dt>事件唯一键</dt>
              <dd class="mono detail-key">{{ detail.alarm.event_key }}</dd>
            </div>
          </dl>

          <section class="handle-section">
            <h3>处理告警</h3>
            <el-form label-position="top">
              <el-form-item label="处理结果">
                <el-radio-group v-model="statusForm.status">
                  <el-radio-button value="processed">已处理</el-radio-button>
                  <el-radio-button value="ignored">已忽略</el-radio-button>
                </el-radio-group>
              </el-form-item>
              <el-form-item label="处理备注">
                <el-input
                  v-model="statusForm.remark"
                  type="textarea"
                  :rows="3"
                  maxlength="500"
                  show-word-limit
                  placeholder="记录现场核查结果"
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
            <h3>处理记录</h3>
            <el-timeline v-if="detail.handle_records.length">
              <el-timeline-item
                v-for="item in detail.handle_records"
                :key="item.id"
                :timestamp="formatDateTime(item.handle_time)"
                placement="top"
              >
                <div class="timeline-content">
                  <strong>
                    {{ item.old_status }} → {{ item.new_status }}
                  </strong>
                  <p>{{ item.handle_remark || '未填写备注' }}</p>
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

.detail-heading {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 20px;
  margin-bottom: 18px;
}

.detail-kicker {
  color: var(--orange-700);
  font-family: var(--font-data);
  font-size: 9px;
  font-weight: 700;
  letter-spacing: 0.14em;
}

.detail-heading h2 {
  margin: 5px 0 0;
  color: var(--ink-900);
  font-family: var(--font-display);
  font-size: 22px;
  font-weight: 650;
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
  font-size: 10px;
}

.detail-grid dd {
  margin: 0;
  color: var(--ink-800);
  font-size: 12px;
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
  background: #f7f9f8;
}

.timeline-content strong {
  color: var(--ink-700);
  font-size: 11px;
}

.timeline-content p {
  margin: 5px 0 0;
  color: var(--ink-500);
  font-size: 11px;
  line-height: 1.5;
}
</style>

