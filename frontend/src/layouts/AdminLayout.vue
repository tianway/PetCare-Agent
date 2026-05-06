<script setup>
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessageBox } from 'element-plus'
import { useAuthStore } from '../stores/auth'

const auth = useAuthStore()
const route = useRoute()
const router = useRouter()

const ALL_NAVS = [
  { label: '概览', path: '/admin/dashboard', roles: ['admin', 'doctor', 'reception'] },
  { label: '宠物档案', path: '/admin/pets', roles: ['admin', 'doctor', 'reception'] },
  { label: '问诊记录', path: '/admin/consultations', roles: ['admin', 'doctor', 'reception'] },
  { label: '预约管理', path: '/admin/appointments', roles: ['admin', 'doctor', 'reception'] },
  { label: '医生管理', path: '/admin/doctors', roles: ['admin'] },
  { label: '服务价格', path: '/admin/services', roles: ['admin'] },
  { label: '在售宠物', path: '/admin/sale-pets', roles: ['admin'] },
]

const navs = computed(() =>
  ALL_NAVS.filter((n) => !auth.role || n.roles.includes(auth.role))
)

const roleLabel = computed(() => {
  const map = { admin: '管理员', doctor: '医生', reception: '前台' }
  return map[auth.role] || ''
})

async function onLogout() {
  try {
    await ElMessageBox.confirm('确定要登出吗？', '提示', { type: 'warning' })
    auth.clear()
    router.push('/admin/login')
  } catch { /* 用户取消 */ }
}
</script>

<template>
  <div class="admin-shell">
    <aside class="admin-sidebar">
      <div class="sidebar-brand">
        <p class="brand-eyebrow">PetCare-Agent</p>
        <h1>后台管理</h1>
      </div>
      <nav class="sidebar-nav">
        <router-link
          v-for="nav in navs"
          :key="nav.path"
          :to="nav.path"
          class="sidebar-link"
          :class="{ active: route.path.startsWith(nav.path) }"
        >
          {{ nav.label }}
        </router-link>
      </nav>
      <div class="sidebar-footer">
        <div v-if="auth.isAuthenticated" class="user-info">
          <p class="user-name">{{ auth.displayName }}</p>
          <p class="user-role">{{ roleLabel }}</p>
          <el-button size="small" plain @click="onLogout" style="width: 100%; margin-top: 8px;">登出</el-button>
        </div>
        <router-link to="/" class="back-link">← 返回用户端</router-link>
      </div>
    </aside>
    <main class="admin-main">
      <RouterView />
    </main>
  </div>
</template>

<style scoped>
.admin-shell {
  display: flex;
  min-height: 100vh;
}
.admin-sidebar {
  width: 220px;
  background: #1f3a47;
  color: #e2eef2;
  display: flex;
  flex-direction: column;
  flex-shrink: 0;
  padding: 20px 0;
}
.sidebar-brand {
  padding: 0 20px 16px;
  border-bottom: 1px solid #2c4d5d;
}
.brand-eyebrow {
  margin: 0 0 4px;
  font-size: 12px;
  color: #8aa6b3;
}
.sidebar-brand h1 {
  margin: 0;
  font-size: 18px;
  color: #fff;
}
.sidebar-nav {
  flex: 1;
  padding: 12px 0;
  display: flex;
  flex-direction: column;
}
.sidebar-link {
  color: #cfdce2;
  padding: 10px 20px;
  text-decoration: none;
  font-size: 14px;
  border-left: 3px solid transparent;
  transition: background 0.15s, color 0.15s, border-color 0.15s;
}
.sidebar-link:hover {
  background: #2c4d5d;
  color: #fff;
}
.sidebar-link.active {
  background: #16677a;
  color: #fff;
  border-left-color: #5fc6db;
}
.sidebar-footer {
  padding: 12px 20px;
  border-top: 1px solid #2c4d5d;
}
.user-info { margin-bottom: 12px; }
.user-name { color: #fff; font-size: 14px; margin: 0; font-weight: 500; }
.user-role { color: #8aa6b3; font-size: 12px; margin: 2px 0 0; }
.back-link {
  color: #8aa6b3;
  text-decoration: none;
  font-size: 13px;
}
.back-link:hover { color: #fff; }
.admin-main {
  flex: 1;
  background: #f4f7f9;
  padding: 24px;
  overflow-x: auto;
}
@media (max-width: 768px) {
  .admin-shell { flex-direction: column; }
  .admin-sidebar { width: 100%; flex-direction: row; flex-wrap: wrap; padding: 12px; }
  .sidebar-brand { width: 100%; padding: 0 0 12px; border-bottom: 1px solid #2c4d5d; }
  .sidebar-nav { flex-direction: row; flex-wrap: wrap; padding: 8px 0; }
  .sidebar-link { border-left: none; border-bottom: 3px solid transparent; padding: 8px 12px; }
  .sidebar-link.active { border-left: none; border-bottom-color: #5fc6db; }
  .admin-main { padding: 16px; }
}
</style>
