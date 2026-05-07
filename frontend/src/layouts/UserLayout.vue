<script setup>
import AppHeader from '../components/AppHeader.vue'
import ChatFloatingBubble from '../components/ChatFloatingBubble.vue'
</script>

<template>
  <AppHeader />
  <main class="page">
    <RouterView />
  </main>
  <ChatFloatingBubble />
</template>

<style scoped>
.page {
  margin: 0 auto;
  max-width: 1280px;
  padding: 24px;
}
@media (max-width: 768px) {
  .page { padding: 16px; }
}
</style>
