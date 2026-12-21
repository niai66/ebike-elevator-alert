import client from './client'

export async function listAlarms(params) {
  const response = await client.get('/alarms', { params })
  return response.data
}

export async function getAlarmDetail(id) {
  const response = await client.get(`/alarms/${id}`)
  return response.data
}

export async function updateAlarmStatus(id, payload) {
  const response = await client.put(`/alarms/${id}/status`, payload)
  return response.data
}

export async function getAlarmImageBlob(id) {
  return client.get(`/alarms/${id}/image`, {
    responseType: 'blob',
  })
}

