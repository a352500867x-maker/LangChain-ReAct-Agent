export interface User {
  id: string
  email: string
  display_name: string
  role: 'user' | 'admin'
}

export interface Conversation {
  id: string
  title: string
  created_at: string
  updated_at: string
}

export interface Citation {
  document_id: string
  filename: string
  page: number | null
  chunk_id: string
  snippet: string
  score: number
}

export interface ChatMessage {
  id?: string
  role: 'user' | 'assistant'
  content: string
  citations?: Citation[]
  citations_json?: string
  created_at?: string
  runId?: string
  pendingTicketQuery?: string
  feedbackRating?: number
}

export interface TraceStep {
  id: string
  label: string
  detail: string
  state: 'running' | 'done' | 'error'
}

export interface KnowledgeDocument {
  id: string
  filename: string
  source: 'admin_upload' | 'bundled_demo' | string
  content_type: string | null
  sha256: string
  version: number
  status: string
  chunk_count: number
  created_at: string
}
