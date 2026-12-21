import client from './client'

export async function getSystemSettings() {
  const response = await client.get('/settings')
  return response.data
}

export async function updateSystemSettings(payload) {
  const response = await client.put('/settings', payload)
  return response.data
}

