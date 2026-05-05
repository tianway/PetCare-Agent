import { request } from './client'
export const sendChat = (payload) => request('/api/agent/chat', { method: 'POST', body: payload })