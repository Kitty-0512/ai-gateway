<script setup>
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { useRouter } from 'vue-router'
import { role, logout } from '@/auth'

const route = useRoute()
const router = useRouter()

const activeMenu = computed(() => route.path)

const menuItems = [
  { path: '/dashboard',     label: '经营概览',    icon: 'DataBoard' },
  { path: '/analysis',      label: '智能查询',    icon: 'TrendCharts' },
  { path: '/sql-workspace', label: 'SQL 工作台',  icon: 'Document' },
  { path: '/ecommerce-admin', label: '数据管理', icon: 'Goods' },
  { path: '/shop', label: '演示商城', icon: 'Shop' },
]
const visibleMenuItems = computed(() => menuItems.filter((item) => role.value === 'admin' || item.path === '/shop' || item.path === '/dashboard' || (role.value === 'analyst' && item.path !== '/ecommerce-admin')))
const roleName = computed(() => ({ admin: '管理员', analyst: '分析员', viewer: '访客' })[role.value] || '')
async function signOut() { await logout(); router.replace('/login') }
</script>

<template>
  <div class="app-layout">
    <!-- ═══ Sidebar ═══ -->
    <aside class="app-sidebar">
      <div class="sidebar-brand">
        <span class="brand-icon">序</span>
        <div class="brand-copy">
          <span class="brand-text">商序</span>
          <span class="brand-sub">COMMERCE INTELLIGENCE</span>
        </div>
      </div>

      <el-menu
        :default-active="activeMenu"
        :router="true"
        class="sidebar-menu"
      >
        <el-menu-item
          v-for="item in visibleMenuItems"
          :key="item.path"
          :index="item.path"
        >
          <el-icon><component :is="item.icon" /></el-icon>
          <span>{{ item.label }}</span>
        </el-menu-item>
      </el-menu>

      <div class="sidebar-footer">
        <span class="status-text">{{ roleName }}</span>
        <button type="button" class="logout-btn" @click="signOut">退出</button>
      </div>
    </aside>

    <!-- ═══ Main Content ═══ -->
    <main class="app-main">
      <router-view />
    </main>
  </div>
</template>

<style scoped>
.app-layout {
  display: flex;
  height: 100vh;
  width: 100%;
  background: #f8fafc;
}

/* ── Sidebar ── */
.app-sidebar {
  width: 220px;
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  background: #ffffff;
  border-right: 1px solid #e2e8f0;
}

.sidebar-brand {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 20px 18px 16px;
}

.brand-icon {
  color: #2563eb;
  display: flex;
  align-items: center;
}

.brand-copy {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.brand-text {
  font-size: 15px;
  font-weight: 700;
  color: #1e293b;
  letter-spacing: -0.01em;
  line-height: 1.2;
}

.brand-sub {
  font-size: 11px;
  font-weight: 500;
  color: #64748b;
  line-height: 1.2;
}

.sidebar-menu {
  flex: 1;
  padding: 0 8px;
  border-right: none;
}

.sidebar-menu :deep(.el-menu-item) {
  border-radius: 6px;
  margin: 2px 0;
  height: 40px;
  line-height: 40px;
  font-size: 13px;
  color: #475569;
  font-weight: 500;
}

.sidebar-menu :deep(.el-menu-item:hover) {
  background: #f1f5f9;
  color: #1e293b;
}

.sidebar-menu :deep(.el-menu-item.is-active) {
  background: #eff6ff;
  color: #2563eb;
  font-weight: 600;
}

.sidebar-menu :deep(.el-menu-item .el-icon) {
  font-size: 18px;
}

/* ── Sidebar Footer ── */
.sidebar-footer {
  padding: 12px 18px;
  border-top: 1px solid #e2e8f0;
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.status-indicator {
  display: flex;
  align-items: center;
  gap: 6px;
}

.status-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: #059669;
}

.status-text {
  font-size: 12px;
  color: #64748b;
  font-weight: 500;
}

.version-text {
  font-size: 11px;
  color: #94a3b8;
}

/* ── Main ── */
.app-main {
  flex: 1;
  min-width: 0;
  overflow-y: auto;
  overflow-x: hidden;
}
.logout-btn { border: 0; background: none; color: #6c8a75; font-size: 11px; cursor: pointer; }

/* Quiet product navigation */
.app-layout { background: #f7f9f6; }
.app-sidebar { width: 234px; background: #fdfefd; border-right-color: #e3e9e2; }
.sidebar-brand { padding: 29px 21px 27px; gap: 11px; }
.brand-icon { width: 35px; height: 35px; display: grid; place-items: center; border-radius: 8px; background: #1c654b; color: #fff; font-family: Georgia, 'Noto Serif SC', serif; font-size: 18px; }
.brand-text { color: #1d2c23; font-size: 17px; letter-spacing: .08em; }
.brand-sub { color: #9ba99c; font-size: 8px; letter-spacing: .12em; white-space: nowrap; }
.sidebar-menu { padding: 8px 12px; background: transparent; }
.sidebar-menu :deep(.el-menu-item) { height: 43px; line-height: 43px; margin: 4px 0; padding-left: 13px !important; color: #6d7c70; font-size: 12px; border-radius: 6px; }
.sidebar-menu :deep(.el-menu-item .el-icon) { font-size: 16px; margin-right: 12px; }
.sidebar-menu :deep(.el-menu-item:hover) { background: #f0f4ee; color: #244433; }
.sidebar-menu :deep(.el-menu-item.is-active) { color: #1d6a4d; background: #e9f2e9; font-weight: 650; }
.sidebar-footer { border-top-color: #e9eee8; padding: 17px 21px; }
.status-dot { background: #2c8966; }
.status-text, .version-text { color: #93a098; font-size: 10px; }
@media (max-width: 760px) { .app-sidebar { width: 64px; } .brand-copy, .sidebar-menu :deep(.el-menu-item span), .sidebar-footer { display: none; } .sidebar-brand { padding: 20px 14px; } .sidebar-menu { padding: 0 7px; } .sidebar-menu :deep(.el-menu-item) { padding: 0 14px !important; } .sidebar-menu :deep(.el-menu-item .el-icon) { margin: 0; } }
</style>
