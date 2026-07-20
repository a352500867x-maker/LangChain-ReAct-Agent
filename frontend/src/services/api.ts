import axios from 'axios'
import type { Citation, User } from '../types'

const baseURL = import.meta.env.VITE_API_URL || '/api/v1'

export const api = axios.create({ baseURL })

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('robocare_access_token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      localStorage.removeItem('robocare_access_token')
      localStorage.removeItem('robocare_refresh_token')
      localStorage.removeItem('robocare_user')
    }
    return Promise.reject(error)
  },
)

interface StreamHandlers {
  onStart: (payload: { run_id: string; intent: string }) => void
  onToolStart: (payload: { tool: string; label: string; summary?: string }) => void
  onToolFinish: (payload: Record<string, unknown>) => void
  onToken: (token: string) => void
  onCitations: (citations: Citation[]) => void
  onFinish: (payload: { run_id: string; latency_ms: number }) => void
  onError: (message: string) => void
}

export async function streamChat(
  conversationId: string,
  message: string,
  handlers: StreamHandlers,
  confirmAction = false,
) {
  const token = localStorage.getItem('robocare_access_token')
  const response = await fetch(`${baseURL}/chat/stream`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: JSON.stringify({ conversation_id: conversationId, message, confirm_action: confirmAction }),
  })
  if (!response.ok || !response.body) throw new Error('无法连接智能服务')
  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  while (true) {
    const { value, done } = await reader.read()
    buffer += decoder.decode(value || new Uint8Array(), { stream: !done })
    const blocks = buffer.split('\n\n')
    buffer = blocks.pop() || ''
    for (const block of blocks) {
      let event = 'message'
      let data = '{}'
      for (const line of block.split('\n')) {
        if (line.startsWith('event:')) event = line.slice(6).trim()
        if (line.startsWith('data:')) data = line.slice(5).trim()
      }
      const payload = JSON.parse(data)
      if (event === 'run_started') handlers.onStart(payload)
      else if (event === 'tool_started') handlers.onToolStart(payload)
      else if (event === 'tool_finished') handlers.onToolFinish(payload)
      else if (event === 'token') handlers.onToken(payload.content)
      else if (event === 'citations') handlers.onCitations(payload.items)
      else if (event === 'run_finished') handlers.onFinish(payload)
      else if (event === 'error') handlers.onError(payload.message)
    }
    if (done) break
  }
}

export type AuthResponse = {
  access_token: string
  refresh_token: string
  user: User
}
