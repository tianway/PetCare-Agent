import { request } from './client'
export const createOwner = (data) => request('/api/owners', { method: 'POST', body: data })
export const getTriage = (data) => request('/api/agent/triage', { method: 'POST', body: data })