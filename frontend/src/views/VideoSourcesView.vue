<script setup>
import {
  Aim,
  Delete,
  Edit,
  Plus,
  Refresh,
  Search,
  UploadFilled,
} from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'

import {
  createVideoSource,
  deleteVideoSource,
  listVideoSources,
  updateVideoSource,
  uploadVideo,
} from '../api/videos'
import PageHeader from '../components/PageHeader.vue'
import PaginationFooter from '../components/PaginationFooter.vue'
import StatusPill from '../components/StatusPill.vue'
import { useAuthStore } from '../stores/auth'
import { getErrorMessage } from '../utils/errors'
import {
  formatDateTime,
  formatDuration,
  formatFileSize,
} from '../utils/format'

const router = useRouter()
const auth = useAuthStore()
const loading = ref(false)
const rows = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const statusUpdatingIds = reactive(new Set())
const filters = reactive({
  source_type: '',
  status: '',
  creator: '',
})

const cameraDialog = ref(false)
const cameraSaving = ref(false)
const cameraEditingId = ref(null)
const cameraFormRef = ref(null)
const cameraForm = reactive({
  name: '',
  building_name: '',
  elevator_name: '',
  location: '',
  source_uri: '',
  enabled: true,
})

const uploadDialog = ref(false)
const uploadFile = ref(null)
const uploadName = ref('')
const uploadBuilding = ref('')
const uploadElevator = ref('')
const uploadLocation = ref('')
const uploading = ref(false)
const uploadProgress = ref(0)
const fileList = ref([])

function validateCameraName(_rule, value, callback) {
  if (!String(value || '').trim()) return callback(new Error('请输入设备名称'))
  callback()
}

function validateRtspAddress(_rule, value, callback) {
  const normalized = String(value || '').trim()
  if (!normalized) {
    if (!cameraEditingId.value) return callback(new Error('请输入 RTSP 地址'))
    return callback()
  }
  if (!/^rtsps?:\/\/[^\s/]+/i.test(normalized)) {
    return callback(new Error('请输入 rtsp:// 或 rtsps:// 开头的完整地址'))
  }
  if (normalized.includes('***:***@')) {
    return callback(new Error('请输入完整地址，不能提交脱敏后的地址'))
  }
  callback()
}

const cameraRules = {
  name: [{ validator: validateCameraName, trigger: 'blur' }],
  source_uri: [{ validator: validateRtspAddress, trigger: 'blur' }],
}

function canManageRow(row) {
  return auth.isAdmin || row.created_by === auth.user?.id
}

function isCamera(row) {
  return ['rtsp', 'camera'].includes(row.source_type)
}

function sourceAddress(row) {
  if (row.source_type === 'rtsp') return row.source_uri || '未填写 RTSP 地址'
  if (row.source_type === 'camera') return '浏览器电脑摄像头'
  return row.original_filename || row.storage_path || '本地视频'
}

async function load() {
  loading.value = true
  try {
    const data = await listVideoSources({
      page: page.value,
      page_size: pageSize.value,
      source_type: filters.source_type || undefined,
      status: filters.status || undefined,
      creator: auth.isAdmin ? filters.creator.trim() || undefined : undefined,
    })
    rows.value = data.items
    total.value = data.total
  } catch (error) {
    ElMessage.error(getErrorMessage(error, '加载摄像头失败'))
  } finally {
    loading.value = false
  }
}

function applyFilters() {
  page.value = 1
  load()
}

function resetFilters() {
  Object.assign(filters, { source_type: '', status: '', creator: '' })
  page.value = 1
  load()
}

function changePage(value) {
  page.value = value
  load()
}

function resetCameraForm() {
  cameraEditingId.value = null
  Object.assign(cameraForm, {
    name: '',
    building_name: '',
    elevator_name: '',
    location: '',
    source_uri: '',
    enabled: true,
  })
  cameraFormRef.value?.clearValidate()
}

function openCreateCamera() {
  resetCameraForm()
  cameraDialog.value = true
}

function openEditCamera(row) {
  cameraEditingId.value = row.id
  const visibleAddress = row.source_uri || ''
  Object.assign(cameraForm, {
    name: row.name,
    building_name: row.building_name || '',
    elevator_name: row.elevator_name || '',
    location: row.location || '',
    source_uri: visibleAddress.includes('***:***@') ? '' : visibleAddress,
    enabled: row.enabled,
  })
  cameraDialog.value = true
}

async function submitCamera() {
  const valid = await cameraFormRef.value?.validate().catch(() => false)
  if (!valid) return
  cameraSaving.value = true
  const payload = {
    name: cameraForm.name.trim(),
    building_name: cameraForm.building_name.trim() || null,
    elevator_name: cameraForm.elevator_name.trim() || null,
    location: cameraForm.location.trim() || null,
    enabled: cameraForm.enabled,
  }
  const uri = cameraForm.source_uri.trim()
  if (uri) payload.source_uri = uri

  try {
    if (cameraEditingId.value) {
      await updateVideoSource(cameraEditingId.value, payload)
      ElMessage.success('监控设备已更新')
    } else {
      await createVideoSource({ ...payload, source_type: 'rtsp' })
      ElMessage.success('监控设备已登记')
      page.value = 1
    }
    cameraDialog.value = false
    await load()
  } catch (error) {
    ElMessage.error(getErrorMessage(error, '保存监控设备失败'))
  } finally {
    cameraSaving.value = false
  }
}

async function togglePoint(row) {
  if (!canManageRow(row) || statusUpdatingIds.has(row.id)) return false
  const enabled = !row.enabled
  statusUpdatingIds.add(row.id)
  try {
    const updated = await updateVideoSource(row.id, { enabled })
    Object.assign(row, updated)
    ElMessage.success(
      enabled
        ? isCamera(row) ? '设备配置已启用' : '视频源已开启'
        : isCamera(row) ? '设备配置已停用' : '视频源已停用',
    )
    return true
  } catch (error) {
    ElMessage.error(getErrorMessage(error, '更新启用状态失败'))
    return false
  } finally {
    statusUpdatingIds.delete(row.id)
  }
}

function configureRoi(row) {
  if (!auth.isAdmin || !['file', 'rtsp'].includes(row.source_type)) return
  router.push({ path: '/roi', query: { sourceId: row.id } })
}

async function remove(row) {
  try {
    const fileHint = row.source_type === 'file' ? '及对应本地视频文件' : ''
    await ElMessageBox.confirm(
      `确认删除“${row.name}”${fileHint}？存在检测任务时系统会拒绝删除。`,
      '删除设备',
      { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消' },
    )
    await deleteVideoSource(row.id)
    ElMessage.success('监控设备已删除')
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
    ElMessage.error(getErrorMessage(error, '删除监控设备失败'))
  }
}

function openUpload() {
  uploadFile.value = null
  uploadName.value = ''
  uploadBuilding.value = ''
  uploadElevator.value = ''
  uploadLocation.value = ''
  uploadProgress.value = 0
  fileList.value = []
  uploadDialog.value = true
}

function handleFileChange(file) {
  uploadFile.value = file.raw
  fileList.value = [file]
  if (!uploadName.value) {
    uploadName.value = file.name.replace(/\.[^.]+$/, '')
  }
}

function handleFileRemove() {
  uploadFile.value = null
  fileList.value = []
}

async function submitUpload() {
  if (!uploadFile.value) {
    ElMessage.warning('请选择视频文件')
    return
  }
  uploading.value = true
  uploadProgress.value = 0
  try {
    await uploadVideo({
      file: uploadFile.value,
      name: uploadName.value,
      buildingName: uploadBuilding.value,
      elevatorName: uploadElevator.value,
      location: uploadLocation.value,
      onUploadProgress: (event) => {
        if (event.total) {
          uploadProgress.value = Math.round((event.loaded / event.total) * 100)
        }
      },
    })
    ElMessage.success('视频上传成功，请继续配置 ROI')
    uploadDialog.value = false
    page.value = 1
    await load()
  } catch (error) {
    ElMessage.error(getErrorMessage(error, '上传视频失败'))
  } finally {
    uploading.value = false
  }
}

onMounted(load)
</script>

<template>
  <div class="page-shell camera-page">
    <PageHeader
      eyebrow="Camera Registry"
      title="摄像头管理"
      description="登记电梯轿厢摄像头、安装位置和 RTSP 地址，为后续实时拉流与目标检测准备设备档案。"
    >
      <el-button :icon="Refresh" :loading="loading" @click="load">刷新设备</el-button>
      <el-button v-if="auth.isAdmin" :icon="UploadFilled" @click="openUpload">
        上传本地视频
      </el-button>
      <el-button type="primary" :icon="Plus" @click="openCreateCamera">
        新增监控设备
      </el-button>
    </PageHeader>

    <el-alert
      type="info"
      show-icon
      :closable="false"
      class="camera-alert"
      :title="auth.isAdmin
        ? '管理员可查看和管理全部设备；当前阶段保存设备档案，RTSP 拉流与在线探测将在接入阶段启用。'
        : '这里只显示你本人新增的监控设备。当前完成设备登记，实时拉流与在线探测将在后续阶段启用。'"
    />

    <section class="toolbar">
      <div class="filter-row">
        <el-select
          v-model="filters.source_type"
          placeholder="设备类型"
          clearable
          style="width: 150px"
          @change="applyFilters"
        >
          <el-option label="RTSP 摄像头" value="rtsp" />
          <el-option v-if="auth.isAdmin" label="电脑摄像头" value="camera" />
          <el-option v-if="auth.isAdmin" label="本地视频" value="file" />
        </el-select>
        <el-select
          v-model="filters.status"
          placeholder="接入状态"
          clearable
          style="width: 140px"
          @change="applyFilters"
        >
          <el-option label="已接入" value="online" />
          <el-option label="未接入" value="offline" />
        </el-select>
        <el-input
          v-if="auth.isAdmin"
          v-model="filters.creator"
          :prefix-icon="Search"
          clearable
          placeholder="按创建者筛选"
          style="width: 190px"
          @keyup.enter="applyFilters"
          @clear="applyFilters"
        />
        <el-button type="primary" :icon="Search" @click="applyFilters">查询</el-button>
        <el-button @click="resetFilters">重置</el-button>
      </div>
      <div class="caption">
        {{ auth.isAdmin ? '全部设备' : '我的设备' }} · {{ total }} 条
      </div>
    </section>

    <section class="data-panel" v-loading="loading">
      <div class="table-wrap">
        <el-table :data="rows">
          <el-table-column label="设备名称 / 安装位置" min-width="220">
            <template #default="{ row }">
              <div class="source-cell">
                <strong>{{ row.name }}</strong>
                <span>
                  {{ row.building_name || '未填写楼栋' }}
                  · {{ row.elevator_name || '未填写电梯' }}
                </span>
                <span>{{ row.location || '未填写具体安装位置' }}</span>
              </div>
            </template>
          </el-table-column>
          <el-table-column label="类型" width="116">
            <template #default="{ row }">
              <StatusPill :value="row.source_type" />
            </template>
          </el-table-column>
          <el-table-column label="连接地址 / 文件" min-width="235">
            <template #default="{ row }">
              <div class="address-cell">
                <code v-if="row.source_type === 'rtsp'">
                  {{ sourceAddress(row) }}
                </code>
                <span v-else>{{ sourceAddress(row) }}</span>
                <small v-if="row.source_type === 'rtsp'">
                  凭据已隐藏，连接地址仅本人和管理员可见
                </small>
                <small v-else-if="row.source_type === 'file'">
                  {{ formatFileSize(row.file_size) }} · {{ formatDuration(row.duration_seconds) }}
                </small>
                <small v-else>由浏览器授权后提供画面</small>
              </div>
            </template>
          </el-table-column>
          <el-table-column label="创建者" width="130">
            <template #default="{ row }">
              <span class="creator-name">
                {{ row.creator_name || (row.created_by ? `用户 #${row.created_by}` : '系统') }}
              </span>
            </template>
          </el-table-column>
          <el-table-column label="启用状态" width="126">
            <template #default="{ row }">
              <el-switch
                :model-value="row.enabled"
                :loading="statusUpdatingIds.has(row.id)"
                :disabled="!canManageRow(row) || statusUpdatingIds.has(row.id)"
                size="large"
                inline-prompt
                active-text="开"
                inactive-text="关"
                :width="58"
                :before-change="() => togglePoint(row)"
              />
            </template>
          </el-table-column>
          <el-table-column label="接入状态" width="112">
            <template #default="{ row }">
              <el-tag v-if="isCamera(row)" type="info" effect="light" size="small">
                未接入
              </el-tag>
              <StatusPill v-else :value="row.status" />
            </template>
          </el-table-column>
          <el-table-column label="创建时间" min-width="170">
            <template #default="{ row }">
              {{ formatDateTime(row.created_at) }}
            </template>
          </el-table-column>
          <el-table-column label="操作" width="176" fixed="right">
            <template #default="{ row }">
              <div class="row-actions">
                <el-button
                  v-if="isCamera(row) && canManageRow(row)"
                  text
                  :icon="Edit"
                  @click="openEditCamera(row)"
                >
                  编辑
                </el-button>
                <el-button
                  v-if="auth.isAdmin && ['file', 'rtsp'].includes(row.source_type)"
                  text
                  :icon="Aim"
                  title="配置 ROI"
                  @click="configureRoi(row)"
                >
                  ROI
                </el-button>
                <el-button
                  v-if="canManageRow(row)"
                  text
                  type="danger"
                  :icon="Delete"
                  @click="remove(row)"
                >
                  删除
                </el-button>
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
      v-model="cameraDialog"
      :title="cameraEditingId ? '编辑监控设备' : '新增监控设备'"
      width="min(640px, 94vw)"
      destroy-on-close
      @closed="resetCameraForm"
    >
      <el-form
        ref="cameraFormRef"
        :model="cameraForm"
        :rules="cameraRules"
        label-position="top"
        @submit.prevent
      >
        <el-form-item label="设备名称" prop="name">
          <el-input
            v-model="cameraForm.name"
            maxlength="100"
            show-word-limit
            placeholder="例如：A 栋 1 号电梯轿厢摄像头"
          />
        </el-form-item>
        <div class="point-fields">
          <el-form-item label="楼栋">
            <el-input v-model="cameraForm.building_name" placeholder="例如：A 栋" />
          </el-form-item>
          <el-form-item label="电梯名称">
            <el-input v-model="cameraForm.elevator_name" placeholder="例如：1 号电梯" />
          </el-form-item>
        </div>
        <el-form-item label="安装位置">
          <el-input
            v-model="cameraForm.location"
            placeholder="例如：轿厢顶部左前方"
          />
        </el-form-item>
        <el-form-item label="RTSP 连接地址" prop="source_uri">
          <el-input
            v-model="cameraForm.source_uri"
            type="password"
            show-password
            autocomplete="off"
            placeholder="rtsp://192.168.1.10:554/stream"
          />
          <span class="field-help">
            {{
              cameraEditingId && !cameraForm.source_uri
                ? '已保留原连接地址；如需修改，请重新输入包含账号密码的完整地址。'
                : '支持 rtsp:// 或 rtsps://。带认证信息的地址会在列表和日志中自动脱敏。'
            }}
          </span>
        </el-form-item>
        <el-form-item label="启用设备配置">
          <el-switch
            v-model="cameraForm.enabled"
            active-text="启用"
            inactive-text="停用"
          />
          <span class="field-help">启用只表示设备档案可用于后续接入，不代表当前已经在线。</span>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button :disabled="cameraSaving" @click="cameraDialog = false">取消</el-button>
        <el-button type="primary" :loading="cameraSaving" @click="submitCamera">
          {{ cameraEditingId ? '保存修改' : '登记设备' }}
        </el-button>
      </template>
    </el-dialog>

    <el-dialog
      v-model="uploadDialog"
      title="上传本地视频"
      width="min(620px, 92vw)"
      :close-on-click-modal="!uploading"
      :show-close="!uploading"
    >
      <el-form label-position="top" @submit.prevent>
        <el-form-item label="视频源名称">
          <el-input
            v-model="uploadName"
            maxlength="100"
            show-word-limit
            placeholder="例如：1 号楼左电梯"
          />
        </el-form-item>
        <div class="point-fields">
          <el-form-item label="楼栋">
            <el-input v-model="uploadBuilding" placeholder="例如：1号楼" />
          </el-form-item>
          <el-form-item label="电梯名称">
            <el-input v-model="uploadElevator" placeholder="例如：二号电梯" />
          </el-form-item>
        </div>
        <el-form-item label="安装位置">
          <el-input v-model="uploadLocation" placeholder="例如：一层东侧" />
        </el-form-item>
        <el-form-item label="视频文件">
          <el-upload
            drag
            action="#"
            accept=".mp4,.avi,.mov,.mkv,.webm"
            :auto-upload="false"
            :limit="1"
            :file-list="fileList"
            :on-change="handleFileChange"
            :on-remove="handleFileRemove"
            :disabled="uploading"
          >
            <el-icon class="upload-icon"><UploadFilled /></el-icon>
            <div class="upload-copy">
              拖入视频，或点击选择文件
              <small>支持 MP4、AVI、MOV、MKV、WebM，默认最大 512 MB</small>
            </div>
          </el-upload>
        </el-form-item>
        <el-progress
          v-if="uploading || uploadProgress > 0"
          :percentage="uploadProgress"
          :status="uploadProgress === 100 ? 'success' : undefined"
        />
      </el-form>
      <template #footer>
        <el-button :disabled="uploading" @click="uploadDialog = false">取消</el-button>
        <el-button
          type="primary"
          :loading="uploading"
          :disabled="!uploadFile"
          @click="submitUpload"
        >
          上传视频
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.camera-alert {
  margin-bottom: 14px;
}

.source-cell,
.address-cell {
  display: flex;
  min-width: 0;
  flex-direction: column;
}

.source-cell strong {
  overflow: hidden;
  color: var(--ink-900);
  font-size: 13px;
  font-weight: 650;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.source-cell span {
  overflow: hidden;
  margin-top: 3px;
  color: var(--ink-500);
  font-size: 11px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.address-cell code,
.address-cell span {
  overflow: hidden;
  color: var(--ink-700);
  font-family: var(--font-data);
  font-size: 11px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.address-cell small {
  margin-top: 4px;
  color: var(--ink-500);
  font-size: 10px;
}

.creator-name {
  color: var(--ink-700);
  font-size: 12px;
  font-weight: 600;
}

.row-actions {
  display: flex;
  align-items: center;
  white-space: nowrap;
}

.row-actions :deep(.el-button + .el-button) {
  margin-left: 4px;
}

.field-help {
  display: block;
  width: 100%;
  margin-top: 6px;
  color: var(--ink-500);
  font-size: 12px;
  line-height: 1.55;
}

.upload-icon {
  margin-bottom: 8px;
  color: var(--teal-700);
  font-size: 34px;
}

.upload-copy {
  display: flex;
  flex-direction: column;
  color: var(--ink-700);
  font-size: 13px;
  line-height: 1.7;
}

.upload-copy small {
  color: var(--ink-500);
  font-size: 10px;
}

.point-fields {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 14px;
}

@media (max-width: 760px) {
  .filter-row > .el-input,
  .filter-row > .el-select {
    width: 100% !important;
  }
}

@media (max-width: 560px) {
  .point-fields {
    grid-template-columns: 1fr;
  }
}
</style>
