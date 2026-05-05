import { defineStore } from 'pinia'

export const useChatStore = defineStore('chat', {
  state: () => ({
    conversationId: localStorage.getItem('petcare.conversationId') || null,
    messages: [],
  }),
  actions: {
    setConversationId(id) {
      this.conversationId = id
      if (id) localStorage.setItem('petcare.conversationId', id)
    },
    reset() {
      this.conversationId = null
      this.messages = []
      localStorage.removeItem('petcare.conversationId')
    },
  },
})