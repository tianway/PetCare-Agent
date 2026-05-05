<script setup>
import { ElConfigProvider } from 'element-plus'
import zhCn from 'element-plus/es/locale/lang/zh-cn'
import AppHeader from './components/AppHeader.vue'
</script>

<template>
  <ElConfigProvider :locale="zhCn">
    <AppHeader />
    <main class="page">
      <RouterView />
    </main>
  </ElConfigProvider>
</template>

<style>
.page {
  margin: 0 auto;
  max-width: 1280px;
  padding: 24px;
}
@media (max-width: 768px) {
  .page { padding: 16px; }
}
</style>