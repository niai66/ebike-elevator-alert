import client from './client'

export async function loginRequest(payload) {
  const response = await client.post('/auth/login', payload)
  return response.data
}

export async function getCurrentUser() {
  const response = await client.get('/auth/me')
  return response.data
}

export async function logoutRequest() {
  const response = await client.post('/auth/logout')
  return response.data
}

