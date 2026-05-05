<script setup>
import { ref } from 'vue'
import MessageBubble from './MessageBubble.vue'
import { useChatStore } from '../stores/chat'
import { sendChat } from '../api/chat'

const chatStore = useChatStore()
const inputText = ref('')
const loading = ref(false)
const errorMsg = ref('')

async function handleSend() {
  const text = inputText.value.trim()
  if (!text || loading.value) return

  inputText.value = ''
  chatStore.messages.push({ role: 'user', content: text })
  errorMsg.value = ''
  loading.value = true

  try {
    const payload = {
      message: text,
      conversation_id: chatStore.conversationId,
    }
    const res = await sendChat(payload)

    chatStore.messages.push({
      role: 'assistant',
      content: res.reply,
      source: res.source,
      citations: res.citations || [],
      safetyNotice: res.safety_notice || '',
    })
    if (res.conversation_id) {
      chatStore.setConversationId(res.conversation_id)
    }
  } catch (err) {
    errorMsg.value = `发送失败：${err.message}`
    chatStore.messages.push({ role: 'system', content: `错误：${err.message}` })
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="chat-panel">
    <div class="messages">
      <div v-if="!chatStore.messages.length" class="empty-hint">
        输入消息开始问诊
      </div>
      <MessageBubble
        v-for="(msg, i) in chatStore.messages"
        :key="i"
        :role="msg.role"
        :content="msg.content"
        :source="msg.source"
        :citations="msg.citations"
        :safety-notice="msg.safetyNotice"
      />
      <div v-if="loading" class="loading-msg">
        <el-icon class="is-loading"><Loading /></el-icon>
        AI 思考中...
      </div>
    </div>
    <div v-if="errorMsg" class="error-msg">{{ errorMsg }}</div>
    <div class="input-row">
      <el-input
        v-model="inputText"
        placeholder="描述宠物症状或提问..."
        @keyup.enter="handleSend"
      />
      <el-button type="primary" :disabled="loading" @click="handleSend">发送</el-button>
    </div>
  </div>
</template>

<script>
import { Loading } from '@element-plus/icons-vue'
export default { components: { Loading } }
</script>

<style scoped>
.chat-panel {
  display: flex;
  flex-direction: column;
  gap: 16px;
  height: 100%;
}
.messages {
  display: flex;
  flex-direction: column;
  gap: 12px;
  flex: 1;
  overflow-y: auto;
  padding: 8px 0;
}
.empty-hint {
  color: #94a3b8;
  text-align: center;
  padding: 40px 0;
}
.loading-msg {
  display: flex;
  align-items: center;
  gap: 8px;
  color: #64748b;
  font-size: 14px;
  padding: 8px 0;
}
.error-msg {
  color: #dc2626;
  font-size: 13px;
}
.input-row {
  display: flex;
  gap: 10px;
  align-items: center;
}
</style>