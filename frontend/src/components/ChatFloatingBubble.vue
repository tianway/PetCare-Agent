<script setup>
import { ref } from 'vue'
import { useRoute } from 'vue-router'
import { ChatDotRound, Close, Loading } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import MessageBubble from './MessageBubble.vue'
import { useChatStore } from '../stores/chat'
import { sendChat } from '../api/chat'

const route = useRoute()
const chatStore = useChatStore()
const open = ref(false)
const inputText = ref('')
const loading = ref(false)

async function handleSend() {
  const text = inputText.value.trim()
  if (!text || loading.value) return

  inputText.value = ''
  chatStore.messages.push({ role: 'user', content: text })
  loading.value = true

  try {
    const res = await sendChat({ message: text, conversation_id: chatStore.conversationId })
    chatStore.messages.push({
      role: 'assistant',
      content: res.reply,
      intent: res.intent,
      source: res.source,
      citations: res.citations || [],
      safetyNotice: res.safety_notice || '',
    })
    if (res.conversation_id) chatStore.setConversationId(res.conversation_id)
  } catch (err) {
    ElMessage.error(`发送失败：${err.message}`)
    chatStore.messages.push({ role: 'system', content: `错误：${err.message}` })
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <template v-if="route.path !== '/'">
    <!-- expanded panel -->
    <transition name="bubble-panel">
      <div v-if="open" class="bubble-panel">
        <div class="panel-header">
          <span class="panel-title">智能助手</span>
          <div class="panel-actions">
            <el-button link size="small" @click="chatStore.reset()">清空</el-button>
            <el-button link size="small" :icon="Close" @click="open = false" />
          </div>
        </div>
        <div class="panel-messages">
          <div v-if="!chatStore.messages.length" class="panel-empty">输入消息开始问诊</div>
          <MessageBubble
            v-for="(msg, i) in chatStore.messages"
            :key="i"
            :role="msg.role"
            :content="msg.content"
            :intent="msg.intent"
            :source="msg.source"
            :citations="msg.citations"
            :safety-notice="msg.safetyNotice"
          />
          <div v-if="loading" class="panel-loading">
            <el-icon class="is-loading"><Loading /></el-icon>
            AI 思考中...
          </div>
        </div>
        <div class="panel-input">
          <el-input
            v-model="inputText"
            placeholder="描述宠物症状或提问..."
            @keyup.enter="handleSend"
            size="small"
          />
          <el-button type="primary" size="small" :disabled="loading" @click="handleSend">发送</el-button>
        </div>
      </div>
    </transition>

    <!-- toggle button -->
    <button class="bubble-btn" @click="open = !open" :aria-label="open ? '关闭助手' : '打开助手'">
      <el-icon v-if="!open" :size="24"><ChatDotRound /></el-icon>
      <el-icon v-else :size="20"><Close /></el-icon>
      <span v-if="!open && chatStore.messages.length" class="bubble-badge">
        {{ chatStore.messages.length > 9 ? '9+' : chatStore.messages.length }}
      </span>
    </button>
  </template>
</template>

<style scoped>
.bubble-btn {
  position: fixed;
  bottom: 32px;
  right: 32px;
  z-index: 200;
  width: 52px;
  height: 52px;
  border-radius: 50%;
  background: #16677a;
  color: #fff;
  border: none;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 4px 16px rgb(22 103 122 / 40%);
  transition: background 0.15s, transform 0.15s;
}
.bubble-btn:hover { background: #124f5c; transform: scale(1.06); }

.bubble-badge {
  position: absolute;
  top: 2px;
  right: 2px;
  background: #ef4444;
  color: #fff;
  font-size: 10px;
  font-weight: 700;
  border-radius: 999px;
  min-width: 16px;
  height: 16px;
  padding: 0 3px;
  display: flex;
  align-items: center;
  justify-content: center;
  line-height: 1;
}

.bubble-panel {
  position: fixed;
  bottom: 96px;
  right: 32px;
  z-index: 199;
  width: 340px;
  height: 480px;
  background: #fff;
  border: 1px solid #d9e2ec;
  border-radius: 12px;
  box-shadow: 0 8px 32px rgb(31 41 51 / 16%);
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.panel-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 14px;
  border-bottom: 1px solid #e9f0f4;
  background: #f4f7f9;
  flex-shrink: 0;
}
.panel-title { font-size: 14px; font-weight: 600; color: #1f3a47; }
.panel-actions { display: flex; align-items: center; gap: 4px; }

.panel-messages {
  flex: 1;
  overflow-y: auto;
  padding: 12px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.panel-empty { color: #94a3b8; text-align: center; padding: 32px 0; font-size: 13px; }
.panel-loading {
  display: flex;
  align-items: center;
  gap: 6px;
  color: #64748b;
  font-size: 13px;
}

.panel-input {
  display: flex;
  gap: 8px;
  padding: 10px 12px;
  border-top: 1px solid #e9f0f4;
  flex-shrink: 0;
}

/* transition */
.bubble-panel-enter-active,
.bubble-panel-leave-active {
  transition: opacity 0.18s ease, transform 0.18s ease;
}
.bubble-panel-enter-from,
.bubble-panel-leave-to {
  opacity: 0;
  transform: translateY(12px) scale(0.97);
}

@media (max-width: 480px) {
  .bubble-panel { width: calc(100vw - 24px); right: 12px; bottom: 88px; }
  .bubble-btn { right: 16px; bottom: 20px; }
}
</style>
