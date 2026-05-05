<script setup>
import ChatPanel from '../components/ChatPanel.vue'
import { useChatStore } from '../stores/chat'

const chatStore = useChatStore()
</script>

<template>
  <div class="chat-view">
    <div class="chat-toolbar">
      <h2>聊天问诊</h2>
      <el-button size="small" @click="chatStore.reset()">清空对话</el-button>
    </div>
    <div class="chat-body">
      <ChatPanel />
    </div>
  </div>
</template>

<style scoped>
.chat-view {
  display: flex;
  flex-direction: column;
  gap: 16px;
  height: 100%;
}
.chat-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.chat-toolbar h2 {
  margin: 0;
  font-size: 20px;
}
.chat-body {
  flex: 1;
  background: #fff;
  border: 1px solid #d9e2ec;
  border-radius: 8px;
  box-shadow: 0 8px 24px rgb(31 41 51 / 6%);
  padding: 18px;
  min-height: 500px;
  display: flex;
  flex-direction: column;
}
</style>