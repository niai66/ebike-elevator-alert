import { defineStore } from 'pinia'

import {
  getCurrentUser,
  loginRequest,
  logoutRequest,
} from '../api/auth'
import {
  clearAuthToken,
  getAuthToken,
  setAuthToken,
} from '../utils/authStorage'

export const useAuthStore = defineStore('auth', {
  state: () => ({
    token: getAuthToken(),
    user: null,
    loading: false,
  }),
  getters: {
    isAuthenticated: (state) => Boolean(state.token),
    isAdmin: (state) => state.user?.role === 'admin',
  },
  actions: {
    async login(credentials) {
      this.loading = true
      try {
        const data = await loginRequest(credentials)
        this.token = data.access_token
        this.user = data.user
        setAuthToken(data.access_token)
        return data
      } finally {
        this.loading = false
      }
    },
    async loadCurrentUser() {
      if (!this.token) return null
      this.user = await getCurrentUser()
      return this.user
    },
    async logout() {
      try {
        if (this.token) await logoutRequest()
      } finally {
        this.clearSession()
      }
    },
    clearSession() {
      this.token = ''
      this.user = null
      clearAuthToken()
    },
  },
})

