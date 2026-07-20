import { createRouter, createWebHistory } from 'vue-router'
import LoginView from './views/LoginView.vue'
import ChatView from './views/ChatView.vue'
import AdminView from './views/AdminView.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/login', name: 'login', component: LoginView },
    { path: '/', name: 'chat', component: ChatView, meta: { auth: true } },
    { path: '/admin', name: 'admin', component: AdminView, meta: { auth: true, admin: true } },
  ],
})

router.beforeEach((to) => {
  const token = localStorage.getItem('robocare_access_token')
  const user = JSON.parse(localStorage.getItem('robocare_user') || 'null')
  if (to.meta.auth && !token) return '/login'
  if (to.meta.admin && user?.role !== 'admin') return '/'
  if (to.path === '/login' && token) return '/'
})

export default router
