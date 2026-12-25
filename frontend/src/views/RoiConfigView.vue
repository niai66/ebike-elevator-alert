<script setup>
import {
  Aim,
  Check,
  Delete,
  Refresh,
  RefreshLeft,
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
  getRoi,
  getVideoPreviewBlob,
  listAllVideoSources,
  saveRoi,
} from '../api/videos'
import PageHeader from '../components/PageHeader.vue'
import RoiCanvas from '../components/RoiCanvas.vue'
import { useAuthStore } from '../stores/auth'
import { getErrorMessage } from '../utils/errors'

const route = useRoute()
const auth = useAuthStore()
const sources = ref([])
const selectedSourceId = ref(null)
const points = ref([])
const minOverlap = ref(0.15)
const doorLine = ref(null)
const doorLineMargin = ref(0.015)
const drawMode = ref('roi')
const previewUrl = ref('')
const loadingSources = ref(false)
const loadingRoi = ref(false)
const saving = ref(false)
const errorMessage = ref('')

const selectedSource = computed(
  () => sources.value.find((item) => item.id === selectedSourceId.value) || null,
)
const hasEditableContent = computed(() =>
  drawMode.value === 'door'
    ? Boolean(doorLine.value?.start)
    : points.value.length > 0,
)
const hasIncompleteDoorLine = computed(
  () => Boolean(doorLine.value?.start) && !doorLine.value?.end,
)
const canSave = computed(
  () =>
    auth.isAdmin &&
    selectedSourceId.value &&
    points.value.length >= 3 &&
    !hasIncompleteDoorLine.value &&
    !saving.value,
)

async function loadSources() {
  loadingSources.value = true
  try {
    sources.value = (await listAllVideoSources()).filter((source) =>
      ['file', 'rtsp'].includes(source.source_type),
    )
    const requested = Number(route.query.sourceId)
    selectedSourceId.value =
      sources.value.find((item) => item.id === requested)?.id ||
      sources.value[0]?.id ||
      null
  } catch (error) {
    errorMessage.value = getErrorMessage(error, '加载视频源失败')
  } finally {
    loadingSources.value = false
  }
}

function revokePreview() {
  if (previewUrl.value) URL.revokeObjectURL(previewUrl.value)
  previewUrl.value = ''
}

async function loadSourceData() {
  revokePreview()
  points.value = []
  doorLine.value = null
  doorLineMargin.value = 0.015
  errorMessage.value = ''
  if (!selectedSourceId.value) return
  loadingRoi.value = true
  const results = await Promise.allSettled([
    getRoi(selectedSourceId.value),
    getVideoPreviewBlob(selectedSourceId.value),
  ])

  if (results[0].status === 'fulfilled' && results[0].value) {
    points.value = results[0].value.points.map(([x, y]) => [x, y])
    minOverlap.value = results[0].value.min_overlap ?? 0.15
    doorLine.value = results[0].value.door_line
      ? {
          start: [...results[0].value.door_line.start],
          end: [...results[0].value.door_line.end],
          margin: results[0].value.door_line.margin ?? 0.015,
        }
      : null
    doorLineMargin.value = doorLine.value?.margin ?? 0.015
  } else if (results[0].status === 'rejected') {
    errorMessage.value = getErrorMessage(results[0].reason, '加载 ROI 失败')
  }

  if (results[1].status === 'fulfilled') {
    previewUrl.value = URL.createObjectURL(results[1].value)
  } else {
    errorMessage.value ||= getErrorMessage(results[1].reason, '加载视频预览失败')
  }
  loadingRoi.value = false
}

function updatePoints(value) {
  points.value = value
}

function updateDoorLine(value) {
  doorLine.value = value
}

function undoPoint() {
  if (drawMode.value === 'door') {
    if (!doorLine.value?.start) return
    doorLine.value = doorLine.value.end
      ? { ...doorLine.value, end: null }
      : null
    return
  }
  points.value = points.value.slice(0, -1)
}

function clearPoints() {
  if (drawMode.value === 'door') {
    doorLine.value = null
  } else {
    points.value = []
  }
}

async function save() {
  if (!canSave.value) return
  saving.value = true
  try {
    await saveRoi(selectedSourceId.value, {
      points: points.value,
      min_overlap: minOverlap.value,
      door_line:
        doorLine.value?.start && doorLine.value?.end
          ? {
              start: doorLine.value.start,
              end: doorLine.value.end,
              margin: doorLineMargin.value,
            }
          : null,
    })
    ElMessage.success('ROI 已保存')
  } catch (error) {
    ElMessage.error(getErrorMessage(error, '保存 ROI 失败'))
  } finally {
    saving.value = false
  }
}

watch(selectedSourceId, loadSourceData)
onMounted(loadSources)
onBeforeUnmount(revokePreview)
</script>

<template>
  <div class="page-shell">
    <PageHeader
      eyebrow="Cabin Geometry"
      title="ROI 配置"
      description="在真实视频画面上标定轿厢多边形和电梯门线，所有坐标按画面宽高归一化保存。"
    >
      <el-button :icon="Refresh" :loading="loadingSources" @click="loadSources">
        刷新视频源
      </el-button>
      <el-button
        type="primary"
        :icon="Check"
        :disabled="!canSave"
        :loading="saving"
        @click="save"
      >
        保存 ROI
      </el-button>
    </PageHeader>

    <el-alert
      v-if="errorMessage"
      :title="errorMessage"
      type="warning"
      show-icon
      :closable="false"
      class="roi-alert"
    />

    <section class="roi-workspace">
      <article class="panel canvas-panel" v-loading="loadingRoi">
        <div class="canvas-toolbar">
          <div class="source-picker">
            <span>视频源</span>
            <el-select
              v-model="selectedSourceId"
              placeholder="选择视频源"
              filterable
              :loading="loadingSources"
            >
              <el-option
                v-for="source in sources"
                :key="source.id"
                :label="source.name"
                :value="source.id"
              />
            </el-select>
          </div>
          <div class="canvas-actions">
            <el-radio-group v-model="drawMode" size="small">
              <el-radio-button value="roi">轿厢 ROI</el-radio-button>
              <el-radio-button value="door">电梯门线</el-radio-button>
            </el-radio-group>
            <el-button
              :icon="RefreshLeft"
              :disabled="!hasEditableContent"
              @click="undoPoint"
            >
              撤销
            </el-button>
            <el-button
              :icon="Delete"
              :disabled="!hasEditableContent"
              @click="clearPoints"
            >
              清空
            </el-button>
          </div>
        </div>

        <div v-if="selectedSourceId" class="canvas-shell">
          <RoiCanvas
            :image-url="previewUrl"
            :points="points"
            :door-line="doorLine"
            :mode="drawMode"
            :disabled="!previewUrl"
            @update:points="updatePoints"
            @update:door-line="updateDoorLine"
            @image-error="errorMessage = '无法读取视频预览帧'"
          />
          <span class="frame-corner top-left" />
          <span class="frame-corner top-right" />
          <span class="frame-corner bottom-left" />
          <span class="frame-corner bottom-right" />
        </div>
        <div v-else class="empty-hint">请选择视频源</div>
      </article>

      <aside class="panel roi-settings">
        <div class="settings-heading">
          <el-icon><Aim /></el-icon>
          <div>
            <strong>区域参数</strong>
            <span>{{ selectedSource?.name || '未选择' }}</span>
          </div>
        </div>
        <dl class="roi-stats">
          <div>
            <dt>顶点数量</dt>
            <dd class="mono">{{ points.length }}</dd>
          </div>
          <div>
            <dt>门线状态</dt>
            <dd>
              {{
                doorLine?.start && doorLine?.end
                  ? '已标定'
                  : doorLine?.start
                    ? '缺少终点'
                    : '未标定'
              }}
            </dd>
          </div>
          <div>
            <dt>保存格式</dt>
            <dd>归一化多边形</dd>
          </div>
          <div>
            <dt>当前状态</dt>
            <dd>{{ points.length >= 3 ? '可保存' : '顶点不足' }}</dd>
          </div>
        </dl>
        <el-form label-position="top" class="overlap-form">
          <el-form-item label="检测框最小重叠率">
            <el-input-number
              v-model="minOverlap"
              :min="0"
              :max="1"
              :step="0.05"
              :precision="2"
              controls-position="right"
            />
          </el-form-item>
          <el-form-item label="门线迟滞带">
            <el-input-number
              v-model="doorLineMargin"
              :min="0"
              :max="0.25"
              :step="0.005"
              :precision="3"
              controls-position="right"
            />
          </el-form-item>
        </el-form>
        <div class="roi-legend">
          <span><i class="vertex" />顶点</span>
          <span><i class="region" />轿厢 ROI</span>
          <span><i class="door-line" />电梯门线</span>
        </div>
        <p v-if="!auth.isAdmin" class="readonly-note">
          当前账号只能查看 ROI，保存操作需要管理员权限。
        </p>
      </aside>
    </section>
  </div>
</template>

<style scoped>
.roi-alert {
  margin-bottom: 14px;
}

.roi-workspace {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 270px;
  gap: 14px;
}

.canvas-panel {
  min-width: 0;
  padding: 16px;
}

.canvas-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 18px;
  margin-bottom: 14px;
}

.source-picker {
  display: flex;
  align-items: center;
  gap: 10px;
}

.source-picker > span {
  color: var(--ink-600);
  font-size: 12px;
  font-weight: 600;
}

.source-picker .el-select {
  width: 250px;
}

.canvas-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}

.canvas-shell {
  position: relative;
  overflow: hidden;
  border: 1px solid #273842;
  border-radius: 5px;
  background: #101a21;
}

.frame-corner {
  position: absolute;
  width: 20px;
  height: 20px;
  border-color: rgba(109, 147, 238, 0.8);
  pointer-events: none;
}

.frame-corner.top-left {
  top: 8px;
  left: 8px;
  border-top: 1px solid;
  border-left: 1px solid;
}

.frame-corner.top-right {
  top: 8px;
  right: 8px;
  border-top: 1px solid;
  border-right: 1px solid;
}

.frame-corner.bottom-left {
  bottom: 8px;
  left: 8px;
  border-bottom: 1px solid;
  border-left: 1px solid;
}

.frame-corner.bottom-right {
  right: 8px;
  bottom: 8px;
  border-right: 1px solid;
  border-bottom: 1px solid;
}

.roi-settings {
  align-self: start;
  overflow: hidden;
}

.settings-heading {
  display: flex;
  align-items: center;
  gap: 11px;
  padding: 18px;
  border-bottom: 1px solid var(--line-100);
}

.settings-heading > .el-icon {
  color: var(--teal-700);
  font-size: 22px;
}

.settings-heading div {
  display: flex;
  flex-direction: column;
}

.settings-heading strong {
  color: var(--ink-900);
  font-size: 14px;
}

.settings-heading span {
  margin-top: 3px;
  color: var(--ink-500);
  font-size: 10px;
}

.roi-stats {
  margin: 0;
  padding: 8px 18px;
}

.roi-stats div {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 11px 0;
  border-bottom: 1px solid var(--line-100);
}

.roi-stats dt {
  color: var(--ink-500);
  font-size: 11px;
}

.roi-stats dd {
  margin: 0;
  color: var(--ink-800);
  font-size: 11px;
  font-weight: 600;
}

.overlap-form {
  padding: 16px 18px 0;
}

.roi-legend {
  display: flex;
  gap: 16px;
  padding: 4px 18px 18px;
  color: var(--ink-500);
  font-size: 10px;
}

.roi-legend span {
  display: flex;
  align-items: center;
  gap: 6px;
}

.roi-legend i {
  display: inline-block;
}

.roi-legend .vertex {
  width: 7px;
  height: 7px;
  border: 2px solid var(--teal-700);
  border-radius: 50%;
  background: var(--panel);
}

.roi-legend .region {
  width: 16px;
  height: 10px;
  border: 1px solid var(--blue-600);
  background: rgba(18, 79, 127, 0.18);
}

.roi-legend .door-line {
  width: 18px;
  height: 0;
  border-top: 3px solid #f2a33a;
}

.readonly-note {
  margin: 0;
  padding: 14px 18px 18px;
  border-top: 1px solid var(--line-100);
  color: var(--ink-500);
  font-size: 10px;
  line-height: 1.6;
}

@media (max-width: 980px) {
  .roi-workspace {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 620px) {
  .canvas-toolbar {
    align-items: flex-start;
    flex-direction: column;
  }

  .source-picker {
    width: 100%;
    align-items: flex-start;
    flex-direction: column;
  }

  .source-picker .el-select {
    width: 100%;
  }
}
</style>

