const dateTimeFormatter = new Intl.DateTimeFormat('zh-CN', {
  timeZone: 'Asia/Shanghai',
  year: 'numeric',
  month: '2-digit',
  day: '2-digit',
  hour: '2-digit',
  minute: '2-digit',
  second: '2-digit',
  hour12: false,
})

export function formatDateTime(value) {
  if (!value) return '—'
  const normalized =
    typeof value === 'string' &&
    /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?$/.test(value)
      ? `${value}Z`
      : value
  const date = new Date(normalized)
  return Number.isNaN(date.getTime()) ? value : dateTimeFormatter.format(date)
}

export function toUtcQueryString(value) {
  if (!value) return undefined
  const normalized =
    typeof value === 'string' &&
    /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}$/.test(value)
      ? `${value}+08:00`
      : value
  const date = new Date(normalized)
  if (Number.isNaN(date.getTime())) return undefined
  return date.toISOString().replace('Z', '')
}

export function formatDuration(seconds) {
  if (seconds === null || seconds === undefined) return '—'
  const total = Math.max(0, Math.round(Number(seconds)))
  const hours = Math.floor(total / 3600)
  const minutes = Math.floor((total % 3600) / 60)
  const remaining = total % 60
  if (hours) return `${hours}时 ${minutes}分`
  if (minutes) return `${minutes}分 ${remaining}秒`
  return `${remaining}秒`
}

export function formatFileSize(bytes) {
  if (bytes === null || bytes === undefined) return '—'
  const value = Number(bytes)
  if (!Number.isFinite(value) || value <= 0) return '0 B'
  const units = ['B', 'KB', 'MB', 'GB']
  const exponent = Math.min(
    Math.floor(Math.log(value) / Math.log(1024)),
    units.length - 1,
  )
  return `${(value / 1024 ** exponent).toFixed(exponent === 0 ? 0 : 1)} ${units[exponent]}`
}

export function formatPercent(value, digits = 0) {
  if (value === null || value === undefined) return '—'
  return `${(Number(value) * 100).toFixed(digits)}%`
}

export function formatTrackId(value) {
  if (value === null || value === undefined) return '—'
  const trackId = Number(value)
  if (!Number.isFinite(trackId)) return String(value)
  if (trackId >= 1_000_000) return `P-${trackId - 1_000_000}`
  return `V-${trackId}`
}

