import axios from 'axios'

import { clearAuthToken, getAuthToken } from '../utils/authStorage'

const client = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || '/api',
  timeout: 20000,
  headers: {
    Accept: 'application/json',
  },
})

client.interceptors.request.use((config) => {
  const token = getAuthToken()
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

client.interceptors.response.use(
  (response) => response.data,
  (error) => {
    if (
      error.response?.status === 401 &&
      getAuthToken() &&
      window.location.pathname !== '/login'
    ) {
      clearAuthToken()
      const redirect = encodeURIComponent(
        `${window.location.pathname}${window.location.search}`,
      )
      window.location.assign(`/login?redirect=${redirect}`)
    }
    return Promise.reject(error)
  },
)

export default client

