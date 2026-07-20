<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth'

const auth = useAuthStore()
const router = useRouter()
const email = ref('demo@robocare.ai')
const password = ref('Demo123!')
const displayName = ref('新用户')
const mode = ref<'login' | 'register'>('login')
const loading = ref(false)
const error = ref('')

async function submit() {
  error.value = ''
  loading.value = true
  try {
    if (mode.value === 'login') await auth.login(email.value, password.value)
    else await auth.register(email.value, displayName.value, password.value)
    router.push('/')
  } catch (reason: any) {
    error.value = reason.response?.data?.detail || '无法完成登录，请检查输入后重试。'
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <main class="login-shell">
    <section class="login-story" aria-label="产品介绍">
      <div class="brand brand--light"><span class="brand-mark">R</span><strong>智扫通</strong><small>RoboCare AI</small></div>
      <div class="story-copy">
        <p class="eyebrow">智能设备服务台</p>
        <h1>让每一次故障<br />都有清晰路径。</h1>
        <p>从问题识别、知识检索到售后处理，Agent 的每一步都可追踪、有依据。</p>
      </div>
      <div class="route-map" aria-hidden="true">
        <span class="route-node route-node--one">识别</span>
        <span class="route-node route-node--two">检索</span>
        <span class="route-node route-node--three">解决</span>
        <svg viewBox="0 0 620 250" preserveAspectRatio="none">
          <path d="M20 190 C130 20 240 235 350 90 S520 30 600 145" />
        </svg>
        <div class="route-bot">●</div>
      </div>
      <p class="story-foot">LANGGRAPH · HYBRID RAG · TRACEABLE ACTIONS</p>
    </section>

    <section class="login-panel">
      <form class="auth-card" @submit.prevent="submit">
        <div>
          <p class="eyebrow">{{ mode === 'login' ? '欢迎回来' : '创建账户' }}</p>
          <h2>{{ mode === 'login' ? '进入设备服务台' : '开始使用智扫通' }}</h2>
          <p class="muted">演示账号已填入，可直接登录体验完整流程。</p>
        </div>
        <label v-if="mode === 'register'">称呼<input v-model="displayName" required minlength="2" autocomplete="name" /></label>
        <label>邮箱<input v-model="email" required type="email" autocomplete="email" /></label>
        <label>密码<input v-model="password" required type="password" minlength="8" autocomplete="current-password" /></label>
        <p v-if="error" class="form-error" role="alert">{{ error }}</p>
        <button class="button button--primary button--wide" :disabled="loading">
          {{ loading ? '正在连接…' : mode === 'login' ? '进入服务台' : '创建并进入' }}
        </button>
        <button class="text-button" type="button" @click="mode = mode === 'login' ? 'register' : 'login'">
          {{ mode === 'login' ? '没有账户？创建一个' : '已有账户？返回登录' }}
        </button>
      </form>
    </section>
  </main>
</template>
