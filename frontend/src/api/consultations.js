import { request } from './client'
export const getConsultations = (params) => request('/api/consultations', { params })
export const createConsultation = (data) => request('/api/consultations', { method: 'POST', body: data })