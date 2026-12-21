import client from './client'

export async function startDetection(payload) {
  const response = await client.post('/detection/start', payload)
  return response.data
}

export async function stopDetection(taskId) {
  const response = await client.post(`/detection/${taskId}/stop`)
  return response.data
}

export async function getDetectionStatus(taskId) {
  const response = await client.get(`/detection/${taskId}/status`)
  return response.data
}

export async function createStreamTicket(taskId) {
  const response = await client.post(`/detection/${taskId}/stream-ticket`)
  return response.data
}

export async function listDetectionTasks(params) {
  const response = await client.get('/detection/tasks', { params })
  return response.data
}

export async function getDetectionTask(taskId) {
  const response = await client.get(`/detection/tasks/${taskId}`)
  return response.data
}

export async function listDetectionRecords(taskId, params) {
  const response = await client.get(`/detection/tasks/${taskId}/records`, {
    params,
  })
  return response.data
}

