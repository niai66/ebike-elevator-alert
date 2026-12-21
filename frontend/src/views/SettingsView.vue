<script setup>
import { Check, Refresh } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { onMounted, reactive, ref } from 'vue'

import {
  getSystemSettings,
  updateSystemSettings,
} from '../api/settings'
import PageHeader from '../components/PageHeader.vue'
import { useAuthStore } from '../stores/auth'
import { getErrorMessage } from '../utils/errors'

const auth = useAuthStore()
const loading = ref(false)
const saving = ref(false)
const form = reactive({
  yolo_confidence: 0.5,
  yolo_iou: 0.45,
  frame_interval: 1,
  violation_entry_frames: 5,
  violation_exit_frames: 10,
  violation_lost_grace_frames: 5,
  alarm_confidence_threshold: 0.35,
  alarm_cooldown_seconds: 15,
  detection_record_interval: 10,
  websocket_result_interval_ms: 500,
})

async function load() {
  loading.value = true
  try {
    Object.assign(form, await getSystemSettings())
  } catch (error) {
    ElMessage.error(getErrorMessage(error, '加载系统设置失败'))
  } finally {
    loading.value = false
  }
}

async function save() {
  saving.value = true
  try {
    Object.assign(
      form,
      await updateSystemSettings({
        yolo_confidence: form.yolo_confidence,
        yolo_iou: form.yolo_iou,
        frame_interval: form.frame_interval,
        violation_entry_frames: form.violation_entry_frames,
        violation_exit_frames: form.violation_exit_frames,
        violation_lost_grace_frames: form.violation_lost_grace_frames,
        alarm_confidence_threshold: form.alarm_confidence_threshold,
        alarm_cooldown_seconds: form.alarm_cooldown_seconds,
        detection_record_interval: form.detection_record_interval,
        websocket_result_interval_ms: form.websocket_result_interval_ms,
      }),
    )
    ElMessage.success('系统设置已保存')
  } catch (error) {
    ElMessage.error(getErrorMessage(error, '保存系统设置失败'))
  } finally {
    saving.value = false
  }
}

onMounted(load)
</script>

<template>
  <div class="page-shell">
    <PageHeader
      eyebrow="Runtime Policy"
      title="系统设置"
      description="设置新检测任务的默认模型阈值、违规确认帧数和实时数据频率。"
    >
      <el-button :icon="Refresh" :loading="loading" @click="load">重新读取</el-button>
      <el-button
        type="primary"
        :icon="Check"
        :disabled="!auth.isAdmin"
        :loading="saving"
        @click="save"
      >
        保存设置
      </el-button>
    </PageHeader>

    <section class="settings-layout" v-loading="loading">
      <article class="panel settings-panel">
        <div class="panel-header">
          <div>
            <h2>模型检测参数</h2>
            <p class="panel-subtitle">作为新任务的初始配置，历史任务保留自己的配置快照。</p>
          </div>
          <span class="group-code mono">YOLO</span>
        </div>
        <div class="panel-body">
          <el-form label-position="top" :disabled="!auth.isAdmin">
            <div class="form-grid">
              <el-form-item label="置信度阈值">
                <el-input-number
                  v-model="form.yolo_confidence"
                  :min="0"
                  :max="1"
                  :step="0.05"
                  :precision="2"
                  controls-position="right"
                />
                <span class="field-note">低于该值的检测框会被丢弃。</span>
              </el-form-item>
              <el-form-item label="IoU 阈值">
                <el-input-number
                  v-model="form.yolo_iou"
                  :min="0"
                  :max="1"
                  :step="0.05"
                  :precision="2"
                  controls-position="right"
                />
                <span class="field-note">用于非极大值抑制。</span>
              </el-form-item>
              <el-form-item label="检测抽帧间隔">
                <el-input-number
                  v-model="form.frame_interval"
                  :min="1"
                  :max="60"
                  controls-position="right"
                />
                <span class="field-note">1 表示每个源帧都执行推理。</span>
              </el-form-item>
            </div>
          </el-form>
        </div>
      </article>

      <article class="panel settings-panel">
        <div class="panel-header">
          <div>
            <h2>违规确认规则</h2>
            <p class="panel-subtitle">帧数均按实际执行推理的帧计算。</p>
          </div>
          <span class="group-code mono">ROI</span>
        </div>
        <div class="panel-body">
          <el-form label-position="top" :disabled="!auth.isAdmin">
            <div class="form-grid">
              <el-form-item label="进入确认帧数">
                <el-input-number
                  v-model="form.violation_entry_frames"
                  :min="1"
                  :max="120"
                  controls-position="right"
                />
                <span class="field-note">连续命中 ROI 后生成告警。</span>
              </el-form-item>
              <el-form-item label="离开确认帧数">
                <el-input-number
                  v-model="form.violation_exit_frames"
                  :min="1"
                  :max="120"
                  controls-position="right"
                />
                <span class="field-note">连续离开后允许下一次告警。</span>
              </el-form-item>
              <el-form-item label="跟踪丢失宽限">
                <el-input-number
                  v-model="form.violation_lost_grace_frames"
                  :min="1"
                  :max="120"
                  controls-position="right"
                />
                <span class="field-note">超过该帧数未出现则结束事件。</span>
              </el-form-item>
              <el-form-item label="告警最低置信度">
                <el-input-number
                  v-model="form.alarm_confidence_threshold"
                  :min="0"
                  :max="1"
                  :step="0.05"
                  :precision="2"
                  controls-position="right"
                />
                <span class="field-note">
                  YOLO 可用较低阈值保持跟踪，但低于此值不会告警。
                </span>
              </el-form-item>
              <el-form-item label="同类告警冷却">
                <el-input-number
                  v-model="form.alarm_cooldown_seconds"
                  :min="0"
                  :max="300"
                  :step="1"
                  controls-position="right"
                />
                <span class="field-note">单位秒，抑制短时间内的重复 track ID 告警。</span>
              </el-form-item>
            </div>
          </el-form>
        </div>
      </article>

      <article class="panel settings-panel">
        <div class="panel-header">
          <div>
            <h2>记录与推送</h2>
            <p class="panel-subtitle">控制数据库抽样频率和浏览器消息负载。</p>
          </div>
          <span class="group-code mono">IO</span>
        </div>
        <div class="panel-body">
          <el-form label-position="top" :disabled="!auth.isAdmin">
            <div class="form-grid">
              <el-form-item label="检测记录抽样间隔">
                <el-input-number
                  v-model="form.detection_record_interval"
                  :min="1"
                  :max="600"
                  controls-position="right"
                />
                <span class="field-note">每隔多少个处理帧写入检测记录。</span>
              </el-form-item>
              <el-form-item label="WebSocket 结果间隔">
                <el-input-number
                  v-model="form.websocket_result_interval_ms"
                  :min="100"
                  :max="10000"
                  :step="100"
                  controls-position="right"
                />
                <span class="field-note">单位毫秒，过小会增加前端渲染压力。</span>
              </el-form-item>
            </div>
          </el-form>
        </div>
      </article>

      <aside class="settings-note">
        <span class="note-rule" />
        <strong>配置作用范围</strong>
        <p>
          修改只影响之后创建的检测任务。已在队列或运行中的任务继续使用启动时保存的配置快照。
        </p>
        <p v-if="!auth.isAdmin" class="danger-text">
          当前账号没有修改系统设置的权限。
        </p>
      </aside>
    </section>
  </div>
</template>

<style scoped>
.settings-layout {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 280px;
  gap: 14px;
}

.settings-panel {
  grid-column: 1;
}

.settings-note {
  position: sticky;
  top: 90px;
  grid-column: 2;
  grid-row: 1 / span 3;
  align-self: start;
  padding: 20px;
  border: 1px solid var(--line-200);
  border-radius: 8px;
  background: #17242c;
  color: #dce5e9;
}

.note-rule {
  display: block;
  width: 34px;
  height: 3px;
  margin-bottom: 18px;
  background: var(--teal-600);
}

.settings-note strong {
  font-family: var(--font-display);
  font-size: 16px;
}

.settings-note p {
  margin: 12px 0 0;
  color: #93a4ad;
  font-size: 11px;
  line-height: 1.75;
}

.group-code {
  color: var(--ink-500);
  font-size: 10px;
  letter-spacing: 0.12em;
}

.form-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 16px;
}

.field-note {
  display: block;
  margin-top: 6px;
  color: var(--ink-500);
  font-size: 10px;
  line-height: 1.5;
}

@media (max-width: 1080px) {
  .settings-layout {
    grid-template-columns: 1fr;
  }

  .settings-panel,
  .settings-note {
    grid-column: 1;
    grid-row: auto;
  }

  .settings-note {
    position: static;
  }
}

@media (max-width: 720px) {
  .form-grid {
    grid-template-columns: 1fr;
  }
}
</style>

