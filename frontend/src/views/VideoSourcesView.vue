<script setup>
import {
  Aim,
  Delete,
  Refresh,
  UploadFilled,
} from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'

import {
  deleteVideoSource,
  listVideoSources,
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
const filters = reactive({
  source_type: '',
  status: '',
})

const uploadDialog = ref(false)
const uploadFile = ref(null)
const uploadName = ref('')
const uploading = ref(false)
const uploadProgress = ref(0)
const fileList = ref([])

async function load() {
  loading.value = true
  try {
    const data = await listVideoSources({
      page: page.value,
      page_size: pageSize.value,
      source_type: filters.source_type || undefined,
      status: filters.status || undefined,
    })
    rows.value = data.items
    total.value = data.total
  } catch (error) {
    ElMessage.error(getErrorMessage(error, '加载视频源失败'))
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

function openUpload() {
  uploadFile.value = null
  uploadName.value = ''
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

function configureRoi(row) {
  router.push({ path: '/roi', query: { sourceId: row.id } })
}

async function remove(row) {
  try {
    await ElMessageBox.confirm(
      `确认删除视频源“${row.name}”及其本地视频文件？存在检测任务时系统会拒绝删除。`,
      '删除视频源',
      { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消' },
    )
    await deleteVideoSource(row.id)
    ElMessage.success('视频源已删除')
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
    ElMessage.error(getErrorMessage(error, '删除视频源失败'))
  }
}

onMounted(load)
</script>

<template>
  <div class="page-shell">
    <PageHeader
      eyebrow="Video Inputs"
      title="视频源管理"
      description="上传本地电梯监控视频、检查视频元数据，并进入 ROI 配置。"
    >
      <el-button :icon="Refresh" :loading="loading" @click="load">刷新</el-button>
      <el-button
        v-if="auth.isAdmin"
        type="primary"
        :icon="UploadFilled"
        @click="openUpload"
      >
        上传视频
      </el-button>
    </PageHeader>

    <section class="toolbar">
      <div class="filter-row">
        <el-select
          v-model="filters.source_type"
          placeholder="视频类型"
          clearable
          style="width: 160px"
          @change="applyFilters"
        >
          <el-option label="本地视频" value="file" />
          <el-option label="电脑摄像头" value="camera" />
          <el-option label="RTSP 视频" value="rtsp" />
        </el-select>
        <el-select
          v-model="filters.status"
          placeholder="视频源状态"
          clearable
          style="width: 150px"
          @change="applyFilters"
        >
          <el-option label="可用" value="active" />
          <el-option label="停用" value="inactive" />
          <el-option label="异常" value="error" />
        </el-select>
      </div>
      <div class="caption">共 {{ total }} 个视频源</div>
    </section>

    <section class="data-panel" v-loading="loading">
      <div class="table-wrap">
        <el-table :data="rows">
          <el-table-column prop="id" label="ID" width="72">
            <template #default="{ row }">
              <span class="mono">#{{ row.id }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="name" label="视频源" min-width="180">
            <template #default="{ row }">
              <div class="source-cell">
                <strong>{{ row.name }}</strong>
                <span>{{ row.original_filename || row.source_type }}</span>
              </div>
            </template>
          </el-table-column>
          <el-table-column label="类型" width="110">
            <template #default="{ row }">
              <StatusPill :value="row.source_type" />
            </template>
          </el-table-column>
          <el-table-column label="视频" min-width="150">
            <template #default="{ row }">
              <span class="mono source-meta">
                {{ row.width || '—' }}×{{ row.height || '—' }}
                · {{ row.fps || '—' }} FPS
              </span>
            </template>
          </el-table-column>
          <el-table-column label="大小 / 时长" min-width="140">
            <template #default="{ row }">
              <div class="source-cell compact">
                <strong>{{ formatFileSize(row.file_size) }}</strong>
                <span>{{ formatDuration(row.duration_seconds) }}</span>
              </div>
            </template>
          </el-table-column>
          <el-table-column label="ROI" width="90">
            <template #default="{ row }">
              <el-tag
                :type="row.roi_config ? 'success' : 'warning'"
                effect="light"
                size="small"
              >
                {{ row.roi_config ? '已配置' : '未配置' }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="状态" width="92">
            <template #default="{ row }">
              <StatusPill :value="row.status" />
            </template>
          </el-table-column>
          <el-table-column label="创建时间" min-width="165">
            <template #default="{ row }">
              {{ formatDateTime(row.created_at) }}
            </template>
          </el-table-column>
          <el-table-column label="操作" width="150" fixed="right">
            <template #default="{ row }">
              <el-button
                text
                :icon="Aim"
                aria-label="配置 ROI"
                title="配置 ROI"
                @click="configureRoi(row)"
              />
              <el-button
                v-if="auth.isAdmin"
                text
                type="danger"
                :icon="Delete"
                aria-label="删除视频源"
                title="删除视频源"
                @click="remove(row)"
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
        <el-button :disabled="uploading" @click="uploadDialog = false">
          取消
        </el-button>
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
.source-cell {
  display: flex;
  min-width: 0;
  flex-direction: column;
}

.source-cell strong {
  overflow: hidden;
  color: var(--ink-800);
  font-size: 13px;
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.source-cell span {
  overflow: hidden;
  margin-top: 3px;
  color: var(--ink-500);
  font-size: 10px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.source-cell.compact strong {
  font-family: var(--font-data);
  font-size: 11px;
  font-weight: 500;
}

.source-meta {
  color: var(--ink-600);
  font-size: 10px;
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
</style>

