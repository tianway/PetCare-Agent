<script setup>
import { useRouter, useRoute } from 'vue-router'

const router = useRouter()
const route = useRoute()

const navs = [
  { label: '聊天问诊', path: '/' },
  { label: '我的档案', path: '/profile' },
  { label: '医生', path: '/doctors' },
  { label: '服务价格', path: '/services' },
  { label: '在售宠物', path: '/sale-pets' },
  { label: '预约', path: '/appointments' },
  { label: '后台', path: '/admin' },
]
</script>

<template>
  <header class="app-header">
    <div class="header-inner">
      <div class="brand">
        <p class="eyebrow">PetCare-Agent</p>
        <h1>宠物医院智能分诊系统</h1>
      </div>
      <nav class="nav-tabs">
        <router-link
          v-for="nav in navs"
          :key="nav.path"
          :to="nav.path"
          class="nav-tab"
          :class="{ active: route.path === nav.path }"
        >
          {{ nav.label }}
        </router-link>
      </nav>
    </div>
  </header>
</template>

<style scoped>
.app-header {
  background: #fff;
  border-bottom: 1px solid #d9e2ec;
  box-shadow: 0 2px 8px rgb(31 41 51 / 6%);
  position: sticky;
  top: 0;
  z-index: 100;
}
.header-inner {
  display: flex;
  align-items: center;
  gap: 32px;
  margin: 0 auto;
  max-width: 1280px;
  padding: 0 24px;
}
.brand {
  padding: 16px 0;
  flex-shrink: 0;
}
.eyebrow {
  color: #52606d;
  font-size: 12px;
  margin: 0 0 4px;
}
h1 {
  font-size: 18px;
  margin: 0;
  color: #16677a;
}
.nav-tabs {
  display: flex;
  gap: 4px;
  flex-wrap: wrap;
}
.nav-tab {
  border-radius: 6px;
  color: #334e68;
  padding: 8px 14px;
  text-decoration: none;
  font-size: 14px;
  transition: background 0.15s, color 0.15s;
}
.nav-tab:hover {
  background: #e5e9ef;
}
.nav-tab.active {
  background: #16677a;
  color: #fff;
}
@media (max-width: 768px) {
  .header-inner {
    flex-direction: column;
    align-items: flex-start;
    gap: 8px;
    padding: 0 16px;
  }
  .nav-tabs {
    overflow-x: auto;
    flex-wrap: nowrap;
    padding-bottom: 8px;
    width: 100%;
  }
}
</style>