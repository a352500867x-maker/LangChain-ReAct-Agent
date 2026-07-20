import { defineStore } from 'pinia'
import { api, type AuthResponse } from '../services/api'
import type { User } from '../types'

export const useAuthStore = defineStore('auth', {
  state: () => ({
    user: JSON.parse(localStorage.getItem('robocare_user') || 'null') as User | null,
  }),
  getters: {
    isAuthenticated: (state) => Boolean(state.user && localStorage.getItem('robocare_access_token')),
    isAdmin: (state) => state.user?.role === 'admin',
  },
  actions: {
    persist(data: AuthResponse) {
      localStorage.setItem('robocare_access_token', data.access_token)
      localStorage.setItem('robocare_refresh_token', data.refresh_token)
      localStorage.setItem('robocare_user', JSON.stringify(data.user))
      this.user = data.user
    },
    async login(email: string, password: string) {
      const { data } = await api.post<AuthResponse>('/auth/login', { email, password })
      this.persist(data)
    },
    async register(email: string, displayName: string, password: string) {
      const { data } = await api.post<AuthResponse>('/auth/register', {
        email,
        display_name: displayName,
        password,
      })
      this.persist(data)
    },
    logout() {
      localStorage.removeItem('robocare_access_token')
      localStorage.removeItem('robocare_refresh_token')
      localStorage.removeItem('robocare_user')
      this.user = null
    },
  },
})
