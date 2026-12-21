<script setup>
import { Delete, Edit, Plus, Refresh } from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { onMounted, reactive, ref } from 'vue'

import {
  createDevice,
  deleteDevice,
  listDevices,
  updateDevice,
} from '../api/devices'
import PageHeader from '../components/PageHeader.vue'
import PaginationFooter from '../components/PaginationFooter.vue'
import StatusPill from '../components/StatusPill.vue'
import { useAuthStore } from '../stores/auth'
import { getErrorMessage } from '../utils/errors'
import { formatDateTime } from '../utils/format'

const auth = useAuthStore()
const loading = ref(false)
const saving = ref(false)
const rows = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const filters = reactive({
  status: '',
  device_type: '',
})
const dialogVisible = ref(false)
const editingId = ref(null)
const formRef = ref(null)
const form = reactive({
  name: '',
  location: '',
  device_type: 'camera',
  status: 'offline',
})

const rules = {
  name: [{ required: true, message: '请输入设备名称', trigger: 'blur' }],
  device_type: [{ required: true, message: '请选择设备类型', trigger: 'change' }],
  status: [{ required: true, message: '请选择设备状态', trigger: 'change' }],
}

async function load() {
  loading.value = true
  try {
    const data = await listDevices({
      page: page.value,
      page_size: pageSize.value,
      status: filters.status || undefined,
      device_type: filters.device_type || undefined,
    })
    rows.value = data.items
    total.value = data.total
  } catch (error) {
    ElMessage.error(getErrorMessage(error, '加载设备失败'))
  } finally {
    loading.value = false
  }
}

function resetForm() {
  editingId.value = null
  Object.assign(form, {
    name: '',
    location: '',
    device_type: 'camera',
    status: 'offline',
  })
  formRef.value?.clearValidate()
}

function openCreate() {
  resetForm()
  dialogVisible.value = true
}

function openEdit(row) {
  editingId.value = row.id
  Object.assign(form, {
    name: row.name,
    location: row.location || '',
    device_type: row.device_type,
    status: row.status,
  })
  dialogVisible.value = true
}

async function submit() {
  const valid = await formRef.value?.validate().catch(() => false)
  if (!valid) return
  saving.value = true
  const payload = {
    ...form,
    location: form.location || null,
  }
  try {
    if (editingId.value) {
      await updateDevice(editingId.value, payload)
      ElMessage.success('设备信息已更新')
    } else {
      await createDevice(payload)
      ElMessage.success('设备已创建')
    }
    dialogVisible.value = false
    await load()
  } catch (error) {
    ElMessage.error(getErrorMessage(error, '保存设备失败'))
  } finally {
    saving.value = false
  }
}

async function remove(row) {
  try {
    await ElMessageBox.confirm(
      `确认删除设备“${row.name}”？有关联视频源时系统会拒绝删除。`,
      '删除设备',
      { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消' },
    )
    await deleteDevice(row.id)
    ElMessage.success('设备已删除')
    if (rows.value.length === 1 && page.value > 1) page.value -= 1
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
    ElMessage.error(getErrorMessage(error, '删除设备失败'))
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

onMounted(load)
</script>

<template>
  <div class="page-shell">
    <PageHeader
      eyebrow="Device Registry"
      title="设备管理"
      description="维护物理摄像头和 RTSP 设备。设备状态用于仪表盘在线数量统计。"
    >
      <el-button :icon="Refresh" :loading="loading" @click="load">刷新</el-button>
      <el-button
        v-if="auth.isAdmin"
        type="primary"
        :icon="Plus"
        @click="openCreate"
      >
        新增设备
      </el-button>
    </PageHeader>

    <section class="toolbar">
      <div class="filter-row">
        <el-select
          v-model="filters.status"
          placeholder="设备状态"
          clearable
          style="width: 150px"
          @change="applyFilters"
        >
          <el-option label="在线" value="online" />
          <el-option label="离线" value="offline" />
          <el-option label="禁用" value="disabled" />
        </el-select>
        <el-select
          v-model="filters.device_type"
          placeholder="设备类型"
          clearable
          style="width: 170px"
          @change="applyFilters"
        >
          <el-option label="电脑摄像头" value="camera" />
          <el-option label="RTSP 设备" value="rtsp_camera" />
        </el-select>
      </div>
      <div class="caption">共 {{ total }} 台设备</div>
    </section>

    <section class="data-panel" v-loading="loading">
      <div class="table-wrap">
        <el-table :data="rows">
          <el-table-column prop="id" label="ID" width="80">
            <template #default="{ row }">
              <span class="mono">#{{ row.id }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="name" label="设备名称" min-width="170" />
          <el-table-column prop="location" label="安装位置" min-width="150">
            <template #default="{ row }">{{ row.location || '—' }}</template>
          </el-table-column>
          <el-table-column label="类型" width="130">
            <template #default="{ row }">
              <StatusPill :value="row.device_type" />
            </template>
          </el-table-column>
          <el-table-column label="状态" width="100">
            <template #default="{ row }">
              <StatusPill :value="row.status" />
            </template>
          </el-table-column>
          <el-table-column label="最后在线" min-width="170">
            <template #default="{ row }">
              {{ formatDateTime(row.last_seen_time) }}
            </template>
          </el-table-column>
          <el-table-column label="操作" width="140" fixed="right">
            <template #default="{ row }">
              <div class="table-actions">
                <el-button
                  v-if="auth.isAdmin"
                  text
                  :icon="Edit"
                  aria-label="编辑设备"
                  title="编辑设备"
                  @click="openEdit(row)"
                />
                <el-button
                  v-if="auth.isAdmin"
                  text
                  type="danger"
                  :icon="Delete"
                  aria-label="删除设备"
                  title="删除设备"
                  @click="remove(row)"
                />
              </div>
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

    <el-dialog
      v-model="dialogVisible"
      :title="editingId ? '编辑设备' : '新增设备'"
      width="min(560px, 92vw)"
      destroy-on-close
    >
      <el-form
        ref="formRef"
        :model="form"
        :rules="rules"
        label-position="top"
        @submit.prevent
      >
        <el-form-item label="设备名称" prop="name">
          <el-input v-model="form.name" maxlength="100" show-word-limit />
        </el-form-item>
        <el-form-item label="安装位置">
          <el-input v-model="form.location" maxlength="255" />
        </el-form-item>
        <div class="form-grid">
          <el-form-item label="设备类型" prop="device_type">
            <el-select v-model="form.device_type">
              <el-option label="电脑摄像头" value="camera" />
              <el-option label="RTSP 设备" value="rtsp_camera" />
            </el-select>
          </el-form-item>
          <el-form-item label="设备状态" prop="status">
            <el-select v-model="form.status">
              <el-option label="在线" value="online" />
              <el-option label="离线" value="offline" />
              <el-option label="禁用" value="disabled" />
            </el-select>
          </el-form-item>
        </div>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="submit">
          保存设备
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.table-actions {
  display: flex;
  gap: 2px;
}

.form-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 14px;
}

@media (max-width: 520px) {
  .form-grid {
    grid-template-columns: 1fr;
  }
}
</style>

