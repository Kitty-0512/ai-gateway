import { createRouter, createWebHistory } from 'vue-router'
import { ensureAuth } from '@/auth'

const routes = [
  { path: '/', redirect: '/shop' },
  { path: '/shop', name: 'Shop', component: () => import('@/views/ShopView.vue') },
  { path: '/login', name: 'Login', component: () => import('@/views/LoginView.vue') },
  {
    path: '/dashboard',
    name: 'Dashboard',
    component: () => import('@/views/DashboardView.vue'),
  },
  {
    path: '/analysis',
    name: 'Analysis',
    component: () => import('@/views/AnalysisView.vue'),
  },
  {
    path: '/sql-workspace',
    name: 'SQLWorkspace',
    component: () => import('@/views/SQLWorkspaceView.vue'),
  },
  {
    path: '/ecommerce-admin',
    name: 'EcommerceAdmin',
    component: () => import('@/views/EcommerceAdminView.vue'),
  },
  {
    path: '/log-diagnosis',
    name: 'LogDiagnosis',
    component: () => import('@/views/LogDiagnosisView.vue'),
  },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

router.beforeEach(async (to) => {
  if (to.path === '/shop') return true
  const role = await ensureAuth()
  if (to.path === '/login') return role ? '/dashboard' : true
  if (!role) return '/login'
  if (role === 'viewer' && !['/dashboard', '/shop'].includes(to.path)) return '/dashboard'
  if (role !== 'admin' && to.path === '/ecommerce-admin') return '/dashboard'
  return true
})

export default router
