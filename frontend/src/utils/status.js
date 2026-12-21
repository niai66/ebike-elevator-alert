const labels = {
  active: '可用',
  inactive: '停用',
  error: '异常',
  online: '在线',
  offline: '离线',
  disabled: '禁用',
  pending: '待处理',
  queued: '排队中',
  running: '运行中',
  stopping: '停止中',
  completed: '已完成',
  failed: '失败',
  stopped: '已停止',
  processed: '已处理',
  ignored: '已忽略',
  NORMAL: '正常',
  DETECTED: '已检测',
  PENDING: '待确认',
  ALARM: '已告警',
  RESET: '已重置',
  camera: '电脑摄像头',
  rtsp_camera: 'RTSP 设备',
  file: '本地视频',
  rtsp: 'RTSP 视频',
}

const tones = {
  active: 'success',
  online: 'success',
  running: 'success',
  completed: 'success',
  processed: 'success',
  pending: 'warning',
  queued: 'warning',
  stopping: 'warning',
  offline: 'info',
  inactive: 'info',
  disabled: 'info',
  ignored: 'info',
  NORMAL: 'info',
  DETECTED: 'warning',
  PENDING: 'warning',
  ALARM: 'danger',
  RESET: 'info',
  error: 'danger',
  failed: 'danger',
  stopped: 'danger',
}

export function statusLabel(value) {
  return labels[value] || value || '—'
}

export function statusTone(value) {
  return tones[value] || 'info'
}

