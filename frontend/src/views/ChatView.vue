<script setup lang="ts">
import { nextTick, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { api, streamChat } from '../services/api'
import { useAuthStore } from '../stores/auth'
import type { ChatMessage, Citation, Conversation, TraceStep } from '../types'

const auth = useAuthStore()
const router = useRouter()
const conversations = ref<Conversation[]>([])
const activeConversation = ref<string>('')
const messages = ref<ChatMessage[]>([])
const input = ref('')
const loading = ref(false)
const traces = ref<TraceStep[]>([])
const selectedCitations = ref<Citation[]>([])
const showSources = ref(false)
const error = ref('')
const messageArea = ref<HTMLElement>()

async function loadConversations() {
  conversations.value = (await api.get<Conversation[]>('/conversations')).data
  if (!activeConversation.value && conversations.value.length) await openConversation(conversations.value[0].id)
  if (!conversations.value.length) await newConversation()
}

async function newConversation() {
  const { data } = await api.post<Conversation>('/conversations', { title: '新对话' })
  conversations.value.unshift(data)
  activeConversation.value = data.id
  messages.value = []
  traces.value = []
}

async function openConversation(id: string) {
  activeConversation.value = id
  const { data } = await api.get<any[]>(`/conversations/${id}/messages`)
  messages.value = data.map((item) => ({
    ...item,
    citations: JSON.parse(item.citations_json || '[]'),
  }))
  traces.value = []
}

async function send(suggested?: string, confirmAction = false) {
  const text = (suggested || input.value).trim()
  if (!text || loading.value) return
  input.value = ''
  error.value = ''
  loading.value = true
  messages.value.push({ role: 'user', content: text })
  const assistant: ChatMessage = { role: 'assistant', content: '', citations: [] }
  let runIntent = ''
  messages.value.push(assistant)
  traces.value = [{ id: 'route', label: '识别问题', detail: '正在选择处理路径', state: 'running' }]
  await scrollBottom()
  try {
    await streamChat(activeConversation.value, text, {
      onStart: ({ run_id, intent }) => {
        runIntent = intent
        assistant.runId = run_id
        traces.value[0] = { id: 'route', label: '识别问题', detail: intentLabel(intent), state: 'done' }
      },
      onToolStart: ({ tool, label, summary }) => traces.value.push({ id: tool, label, detail: summary || '执行中', state: 'running' }),
      onToolFinish: (payload) => {
        const step = traces.value.find((item) => item.id === payload.tool)
        if (step) Object.assign(step, { state: 'done', detail: resultLabel(payload) })
      },
      onToken: (token) => { assistant.content += token; scrollBottom() },
      onCitations: (items) => { assistant.citations = items },
      onFinish: ({ latency_ms }) => {
        traces.value.push({ id: 'answer', label: '生成回答', detail: `${latency_ms} ms`, state: 'done' })
        if (runIntent === 'ticket' && !confirmAction) assistant.pendingTicketQuery = text
      },
      onError: (message) => { error.value = message },
    }, confirmAction)
    await loadConversationListOnly()
  } catch (reason: any) {
    error.value = reason.message || '连接中断，请重新发送。'
    traces.value.push({ id: 'error', label: '执行中断', detail: error.value, state: 'error' })
  } finally {
    loading.value = false
  }
}

function confirmTicket(message: ChatMessage) {
  const query = message.pendingTicketQuery
  if (!query || loading.value) return
  message.pendingTicketQuery = undefined
  send(query, true)
}

async function rate(message: ChatMessage, rating: number) {
  if (!message.runId || message.feedbackRating) return
  await api.post('/feedback', { run_id: message.runId, rating })
  message.feedbackRating = rating
}

function intentLabel(intent: string) {
  return ({ knowledge: '知识问答', troubleshoot: '故障诊断', report: '使用报告', ticket: '售后工单' } as Record<string, string>)[intent] || intent
}
function resultLabel(payload: Record<string, unknown>) {
  const duration = typeof payload.duration_ms === 'number' ? ` · ${payload.duration_ms} ms` : ''
  if (payload.ticket_id) return `工单 ${String(payload.ticket_id).slice(0, 8)}${duration}`
  if (typeof payload.result_count === 'number') return `找到 ${payload.result_count} 条结果${duration}`
  return `执行完成${duration}`
}
async function loadConversationListOnly() { conversations.value = (await api.get<Conversation[]>('/conversations')).data }
async function scrollBottom() { await nextTick(); messageArea.value?.scrollTo({ top: messageArea.value.scrollHeight, behavior: 'smooth' }) }
function inspectSources(items: Citation[]) { selectedCitations.value = items; showSources.value = true }
function logout() { auth.logout(); router.push('/login') }

onMounted(loadConversations)
</script>

<template>
  <div class="workspace">
    <aside class="sidebar">
      <div class="brand"><span class="brand-mark">R</span><strong>智扫通</strong><small>RoboCare AI</small></div>
      <button class="button button--dark button--wide" @click="newConversation">＋ 新建对话</button>
      <p class="nav-label">最近会话</p>
      <nav class="conversation-list" aria-label="会话列表">
        <button v-for="item in conversations" :key="item.id" :class="{ active: item.id === activeConversation }" @click="openConversation(item.id)">
          <span>{{ item.title }}</span><small>{{ new Date(item.updated_at).toLocaleDateString('zh-CN') }}</small>
        </button>
      </nav>
      <div class="profile-block">
        <span class="avatar">{{ auth.user?.display_name.slice(0, 1) }}</span>
        <div><strong>{{ auth.user?.display_name }}</strong><small>{{ auth.user?.role === 'admin' ? '知识库管理员' : '设备用户' }}</small></div>
        <button class="icon-button" title="退出登录" @click="logout">↗</button>
      </div>
    </aside>

    <main class="chat-stage">
      <header class="stage-header">
        <div><p class="eyebrow">设备服务台</p><h1>今天需要解决什么？</h1></div>
        <div class="header-actions"><span class="live-dot">服务在线</span><button v-if="auth.isAdmin" class="button button--ghost" @click="router.push('/admin')">知识库管理</button></div>
      </header>

      <section ref="messageArea" class="message-area" aria-live="polite">
        <div v-if="!messages.length" class="empty-chat">
          <div class="radar"><span></span></div>
          <p class="eyebrow">已连接 RoboCare S9 Max</p>
          <h2>描述现象，我来规划解决路径。</h2>
          <p>回答会标注参考资料，并显示每一步处理状态。</p>
          <div class="suggestion-grid">
            <button @click="send('扫地机器人无法回充，应该如何排查？')"><b>故障诊断</b><span>无法回充，如何排查？</span></button>
            <button @click="send('生成我的本月设备使用报告')"><b>使用报告</b><span>看看本月清扫表现</span></button>
            <button @click="send('日常应该怎样保养滚刷和滤网？')"><b>保养建议</b><span>延长耗材使用寿命</span></button>
          </div>
        </div>
        <article v-for="(message, index) in messages" :key="index" :class="['message', `message--${message.role}`]">
          <div class="message-role">{{ message.role === 'user' ? '你' : 'R' }}</div>
          <div class="message-body"><p>{{ message.content || '正在组织回答…' }}</p><button v-if="message.citations?.length" class="source-button" @click="inspectSources(message.citations)">查看 {{ message.citations.length }} 条资料依据 →</button><button v-if="message.pendingTicketQuery" class="confirm-button" @click="confirmTicket(message)">确认创建售后工单</button><div v-if="message.role === 'assistant' && message.runId" class="feedback-actions" aria-label="评价本次回答"><span>{{ message.feedbackRating ? '感谢反馈' : '这个回答有帮助吗？' }}</span><button :class="{ active: message.feedbackRating === 1 }" :disabled="!!message.feedbackRating" title="有帮助" @click="rate(message, 1)">↑</button><button :class="{ active: message.feedbackRating === -1 }" :disabled="!!message.feedbackRating" title="需改进" @click="rate(message, -1)">↓</button></div></div>
        </article>
        <p v-if="error" class="inline-error">{{ error }}</p>
      </section>

      <form class="composer" @submit.prevent="send()">
        <textarea v-model="input" rows="1" maxlength="4000" placeholder="描述设备问题，或让我生成使用报告…" @keydown.enter.exact.prevent="send()"></textarea>
        <div class="composer-meta"><span>Enter 发送 · 回答仅供设备维护参考</span><button class="send-button" :disabled="loading || !input.trim()">{{ loading ? '···' : '↑' }}</button></div>
      </form>
    </main>

    <aside class="trace-panel">
      <div class="trace-heading"><div><p class="eyebrow">执行轨迹</p><h2>处理路径</h2></div><span class="trace-count">{{ traces.length }}</span></div>
      <div v-if="!traces.length" class="trace-empty"><div class="mini-route">⌁</div><p>发送问题后，这里会显示已执行的检索与工具步骤，不展示模型隐藏思维。</p></div>
      <ol v-else class="trace-list">
        <li v-for="step in traces" :key="step.id" :class="step.state"><i></i><div><strong>{{ step.label }}</strong><span>{{ step.detail }}</span></div></li>
      </ol>
      <div class="trace-note"><span>可追踪</span><p>每次运行都关联唯一 Trace ID，便于定位延迟和失败原因。</p></div>
    </aside>

    <div v-if="showSources" class="drawer-backdrop" @click.self="showSources = false">
      <aside class="source-drawer"><header><div><p class="eyebrow">资料依据</p><h2>本次回答引用</h2></div><button class="icon-button" @click="showSources = false">×</button></header><article v-for="(item, index) in selectedCitations" :key="item.chunk_id" class="source-card"><div><span>资料 {{ index + 1 }}</span><b>{{ Math.round(item.score * 100) }}%</b></div><h3>{{ item.filename }}</h3><small>{{ item.page ? `第 ${item.page} 页` : '文档片段' }}</small><p>{{ item.snippet }}</p></article></aside>
    </div>
  </div>
</template>
