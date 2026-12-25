<script setup>
import { Refresh, VideoPause, View } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { onMounted, reactive, ref } from 'vue'

import {
  getDetectionTask,
  listDetectionTasks,
  stopDetection,
} from '../api/detection'
import { listAllVideoSources } from '../api/videos'
import PageHeader from '../components/PageHeader.vue'
import PaginationFooter from '../components/PaginationFooter.vue'
import StatusPill from '../components/StatusPill.vue'
import { useAuthStore } from '../stores/auth'
import { getErrorMessage } from '../utils/errors'
import { formatDateTime, formatDuration } from '../utils/format'
import { statusLabel } from '../utils/status'

const auth = useAuthStore()
const loading = ref(false)
const rows = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const sources = ref([])
const filters = reactive({ status: '', source_id: '' })
const drawerVisible = ref(false)
const detailLoading = ref(false)
const taskDetail = ref(null)

function sourceName(id) {
  return sources.value.find((item) => item.id === id)?.name || `监控点位 ${id}`
}

async function loadSources() {
  try { sources.value = await listAllVideoSources() } catch { sources.value = [] }
}

async function load() {
  loading.value = true
  try {
    const data = await listDetectionTasks({ page: page.value, page_size: pageSize.value, status: filters.status || undefined, source_id: filters.source_id || undefined })
    rows.value = data.items
    total.value = data.total
  } catch (error) { ElMessage.error(getErrorMessage(error, '加载检测任务失败')) }
  finally { loading.value = false }
}

function applyFilters() { page.value = 1; load() }
function changePage(value) { page.value = value; load() }

async function openDetail(row) {
  drawerVisible.value = true
  detailLoading.value = true
  try { taskDetail.value = await getDetectionTask(row.id) }
  catch (error) { ElMessage.error(getErrorMessage(error, '加载任务详情失败')) }
  finally { detailLoading.value = false }
}

async function stopTask(row) {
  try {
    await stopDetection(row.id)
    ElMessage.info('停止请求已提交')
    await load()
  } catch (error) { ElMessage.error(getErrorMessage(error, '停止任务失败')) }
}

onMounted(() => { loadSources(); load() })
</script>

<template>
  <div class="page-shell">
    <PageHeader eyebrow="Detection Archive" title="检测历史" description="查看每次视频分析的配置、状态、耗时和错误信息。">
      <el-button :icon="Refresh" :loading="loading" @click="load">刷新任务</el-button>
    </PageHeader>

    <section class="toolbar">
      <div class="filter-row">
        <el-select v-model="filters.status" placeholder="任务状态" clearable style="width: 150px" @change="applyFilters">
          <el-option label="排队中" value="queued" />
          <el-option label="运行中" value="running" />
          <el-option label="已完成" value="completed" />
          <el-option label="失败" value="failed" />
          <el-option label="已停止" value="stopped" />
        </el-select>
        <el-select v-model="filters.source_id" placeholder="监控点位" clearable filterable style="width: 210px" @change="applyFilters">
          <el-option v-for="source in sources" :key="source.id" :label="source.name" :value="source.id" />
        </el-select>
      </div>
      <div class="caption">共 {{ total }} 个检测任务</div>
    </section>

    <section class="data-panel" v-loading="loading">
      <div class="table-wrap">
        <el-table :data="rows">
          <el-table-column prop="id" label="任务编号" width="100"><template #default="{ row }"><span class="mono">{{ row.id }}</span></template></el-table-column>
          <el-table-column prop="task_name" label="任务名称" min-width="190" />
          <el-table-column label="监控点位" min-width="150"><template #default="{ row }">{{ sourceName(row.source_id) }}</template></el-table-column>
          <el-table-column label="状态" width="105"><template #default="{ row }"><StatusPill :value="row.status" /></template></el-table-column>
          <el-table-column label="进度" width="100"><template #default="{ row }">{{ row.progress }}%</template></el-table-column>
          <el-table-column label="处理帧数" width="105"><template #default="{ row }"><span class="mono">{{ row.processed_frames }} / {{ row.total_frames ?? '—' }}</span></template></el-table-column>
          <el-table-column label="开始时间" min-width="170"><template #default="{ row }">{{ formatDateTime(row.start_time) }}</template></el-table-column>
          <el-table-column label="操作" width="145" fixed="right">
            <template #default="{ row }">
              <el-button text :icon="View" @click="openDetail(row)">详情</el-button>
              <el-button v-if="auth.isAdmin && ['queued','running'].includes(row.status)" text type="danger" :icon="VideoPause" @click="stopTask(row)" />
            </template>
          </el-table-column>
        </el-table>
      </div>
      <div class="pagination-wrap"><PaginationFooter :page="page" :page-size="pageSize" :total="total" @update:page="changePage" /></div>
    </section>

    <el-drawer v-model="drawerVisible" title="检测任务详情" size="min(680px, 94vw)">
      <div v-loading="detailLoading">
        <template v-if="taskDetail">
          <h2>任务 {{ taskDetail.id }} · {{ taskDetail.task_name }}</h2>
          <el-descriptions :column="2" border>
            <el-descriptions-item label="监控点位">{{ sourceName(taskDetail.source_id) }}</el-descriptions-item>
            <el-descriptions-item label="任务状态">{{ statusLabel(taskDetail.status) }}</el-descriptions-item>
            <el-descriptions-item label="处理进度">{{ taskDetail.progress }}%</el-descriptions-item>
            <el-descriptions-item label="处理帧数">{{ taskDetail.processed_frames }} / {{ taskDetail.total_frames ?? '—' }}</el-descriptions-item>
            <el-descriptions-item label="开始时间">{{ formatDateTime(taskDetail.start_time) }}</el-descriptions-item>
            <el-descriptions-item label="结束时间">{{ formatDateTime(taskDetail.end_time) }}</el-descriptions-item>
            <el-descriptions-item label="运行耗时">{{ formatDuration((new Date(taskDetail.end_time) - new Date(taskDetail.start_time)) / 1000) }}</el-descriptions-item>
            <el-descriptions-item label="创建时间">{{ formatDateTime(taskDetail.created_at) }}</el-descriptions-item>
            <el-descriptions-item v-if="taskDetail.error_message" label="错误信息" :span="2">{{ taskDetail.error_message }}</el-descriptions-item>
          </el-descriptions>
        </template>
      </div>
    </el-drawer>
  </div>
</template>
