<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { api } from '../services/api'
import type { KnowledgeDocument } from '../types'

const router = useRouter()
const documents = ref<KnowledgeDocument[]>([])
const uploading = ref(false)
const dragging = ref(false)
const notice = ref('')
const error = ref('')
const fileInput = ref<HTMLInputElement>()
type EvaluationResult = {
  dataset_size: number
  routing_accuracy: number
  citation_coverage?: number
  recall_at_5: null | { dense: number; hybrid_rrf: number; hybrid_rrf_rerank: number }
}
const evaluation = ref<EvaluationResult>({ dataset_size: 0, routing_accuracy: 0, recall_at_5: null })
const readyCount = computed(() => documents.value.filter((item) => item.status === 'ready').length)
const chunkCount = computed(() => documents.value.reduce((sum, item) => sum + item.chunk_count, 0))

async function load() {
  const [documentsResponse, evaluationResponse] = await Promise.all([
    api.get('/admin/documents'),
    api.get('/admin/evaluation'),
  ])
  documents.value = documentsResponse.data
  evaluation.value = evaluationResponse.data
}

async function upload(file?: File) {
  if (!file) return
  uploading.value = true
  error.value = ''
  notice.value = ''
  const form = new FormData()
  form.append('file', file)
  try {
    const { data } = await api.post('/admin/documents', form)
    notice.value = `已进入索引队列，任务 ${data.job_id.slice(0, 8)}`
    await load()
  } catch (reason: any) {
    error.value = reason.response?.data?.detail || '上传失败，请检查文件。'
  } finally {
    uploading.value = false
  }
}

async function remove(item: KnowledgeDocument) {
  if (!window.confirm(`删除“${item.filename}”及其全部索引？`)) return
  await api.delete(`/admin/documents/${item.id}`)
  await load()
}

async function retry(item: KnowledgeDocument) {
  error.value = ''
  notice.value = ''
  try {
    const { data } = await api.post(`/admin/documents/${item.id}/retry`)
    notice.value = `已重新排队，任务 ${data.job_id.slice(0, 8)}`
    await load()
  } catch (reason: any) {
    error.value = reason.response?.data?.detail || '无法重试该任务。'
  }
}

function drop(event: DragEvent) {
  dragging.value = false
  upload(event.dataTransfer?.files[0])
}

let poller: ReturnType<typeof setInterval> | undefined
onMounted(async () => {
  await load()
  poller = setInterval(() => {
    if (documents.value.some((item) => ['pending', 'processing'].includes(item.status))) load()
  }, 1500)
})
onUnmounted(() => { if (poller) clearInterval(poller) })
</script>

<template>
  <div class="admin-shell">
    <header class="admin-header">
      <div class="brand">
        <span class="brand-mark">R</span><strong>智扫通</strong><small>Knowledge Ops</small>
      </div>
      <button class="button button--ghost" @click="router.push('/')">← 返回服务台</button>
    </header>
    <main class="admin-main">
      <section class="admin-intro">
        <div><p class="eyebrow">知识运营</p><h1>让每条回答<br />都有可靠依据。</h1></div>
        <p>上传产品手册、故障指南和维护资料。系统会异步解析、去重并建立混合索引。</p>
      </section>
      <section class="metric-strip">
        <div><small>可用资料</small><strong>{{ readyCount }}</strong><span>份</span></div>
        <div><small>知识片段</small><strong>{{ chunkCount }}</strong><span>条</span></div>
        <div><small>混合 Recall@5</small><strong>{{ evaluation.recall_at_5 ? `${Math.round(evaluation.recall_at_5.hybrid_rrf * 100)}%` : 'RRF' }}</strong><span>Dense + BM25</span></div>
        <div><small>路由评测</small><strong>{{ Math.round(evaluation.routing_accuracy * 100) }}%</strong><span>{{ evaluation.dataset_size }} 条样本</span></div>
      </section>
      <section v-if="evaluation.recall_at_5" class="eval-comparison" aria-label="检索评测对比">
        <div><p class="eyebrow">可重复评测</p><h2>检索策略对比</h2></div>
        <ol>
          <li><span>Dense</span><b>{{ Math.round(evaluation.recall_at_5.dense * 100) }}%</b></li>
          <li><span>Hybrid RRF</span><b>{{ Math.round(evaluation.recall_at_5.hybrid_rrf * 100) }}%</b></li>
          <li><span>Hybrid + Rerank</span><b>{{ Math.round(evaluation.recall_at_5.hybrid_rrf_rerank * 100) }}%</b></li>
          <li><span>引用覆盖率</span><b>{{ Math.round((evaluation.citation_coverage || 0) * 100) }}%</b></li>
        </ol>
      </section>
      <section class="admin-grid">
        <div class="upload-card">
          <div><p class="eyebrow">添加资料</p><h2>投放到知识处理区</h2></div>
          <button
            :class="['drop-zone', { dragging }]"
            :disabled="uploading"
            @click="fileInput?.click()"
            @dragover.prevent="dragging = true"
            @dragleave="dragging = false"
            @drop.prevent="drop"
          >
            <span class="upload-glyph">⇧</span>
            <strong>{{ uploading ? '正在上传…' : '选择文件或拖放到这里' }}</strong>
            <small>PDF · TXT · Markdown · DOCX，最大 20 MB</small>
          </button>
          <input
            ref="fileInput"
            hidden
            type="file"
            accept=".pdf,.txt,.md,.docx"
            @change="upload(($event.target as HTMLInputElement).files?.[0])"
          />
          <p v-if="notice" class="success-note">{{ notice }}</p>
          <p v-if="error" class="form-error">{{ error }}</p>
        </div>
        <div class="pipeline-card">
          <p class="eyebrow">处理流水线</p>
          <ol>
            <li><b>01</b><span><strong>解析与清洗</strong><small>保留页码和标题层级</small></span></li>
            <li><b>02</b><span><strong>语义切片</strong><small>生成可追踪 Chunk ID</small></span></li>
            <li><b>03</b><span><strong>双路索引</strong><small>Dense + BM25 Sparse</small></span></li>
            <li><b>04</b><span><strong>质量就绪</strong><small>进入可引用知识库</small></span></li>
          </ol>
        </div>
      </section>
      <section class="document-section">
        <div class="section-title">
          <div><p class="eyebrow">资料清单</p><h2>已接入的知识</h2></div>
          <button class="text-button" @click="load">刷新状态</button>
        </div>
        <div class="document-table">
          <div class="table-head">
            <span>文档</span><span>状态</span><span>片段</span><span>版本</span><span></span>
          </div>
          <div v-if="!documents.length" class="table-empty">
            还没有资料。上传第一份产品手册，开始建立知识库。
          </div>
          <div v-for="item in documents" :key="item.id" class="table-row">
            <span>
              <b>{{ item.filename }}</b>
              <small>{{ item.source === 'bundled_demo' ? '演示资料' : '管理员上传' }} · {{ item.sha256.slice(0, 12) }} · {{ new Date(item.created_at).toLocaleDateString('zh-CN') }}</small>
            </span>
            <span><i :class="`status status--${item.status}`"></i>{{ item.status }}</span>
            <span>{{ item.chunk_count }}</span><span>v{{ item.version }}</span>
            <span class="row-actions">
              <button v-if="item.status !== 'processing'" class="retry-link" @click="retry(item)">{{ item.status === 'ready' ? '重建' : '重试' }}</button>
              <button class="danger-link" @click="remove(item)">删除</button>
            </span>
          </div>
        </div>
      </section>
    </main>
  </div>
</template>
