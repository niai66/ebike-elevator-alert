import client from './client'

export async function listDevices(params) {
  const response = await client.get('/devices', { params })
  return response.data
}

export async function createDevice(payload) {
  const response = await client.post('/devices', payload)
  return response.data
}

export async function updateDevice(id, payload) {
  const response = await client.put(`/devices/${id}`, payload)
  return response.data
}

export async function deleteDevice(id) {
  const response = await client.delete(`/devices/${id}`)
  return response.data
}

