import client from './client'

export async function listVideoSources(params) {
  const response = await client.get('/videos', { params })
  return response.data
}

export async function listAllVideoSources(params = {}) {
  const data = await listVideoSources({
    page: 1,
    page_size: 100,
    ...params,
  })
  return data.items
}

export async function getVideoSource(id) {
  const response = await client.get(`/videos/${id}`)
  return response.data
}

export async function createVideoSource(payload) {
  const response = await client.post('/videos', payload)
  return response.data
}

export async function uploadVideo({ file, name, buildingName, elevatorName, location, onUploadProgress }) {
  const formData = new FormData()
  formData.append('file', file)
  if (name?.trim()) formData.append('name', name.trim())
  if (buildingName?.trim()) formData.append('building_name', buildingName.trim())
  if (elevatorName?.trim()) formData.append('elevator_name', elevatorName.trim())
  if (location?.trim()) formData.append('location', location.trim())
  const response = await client.post('/videos/upload', formData, {
    onUploadProgress,
    timeout: 120000,
  })
  return response.data
}

export async function updateVideoSource(id, payload) {
  const response = await client.put(`/videos/${id}`, payload)
  return response.data
}

export async function deleteVideoSource(id) {
  const response = await client.delete(`/videos/${id}`)
  return response.data
}

export async function getRoi(sourceId) {
  const response = await client.get(`/videos/${sourceId}/roi`)
  return response.data
}

export async function saveRoi(sourceId, payload) {
  const response = await client.put(`/videos/${sourceId}/roi`, payload)
  return response.data
}

export async function getVideoPreviewBlob(sourceId) {
  return client.get(`/videos/${sourceId}/preview`, {
    responseType: 'blob',
    timeout: 30000,
  })
}

