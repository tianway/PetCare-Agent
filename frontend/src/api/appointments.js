import { request } from './client'
export const getAppointments = () => request('/api/appointments')
export const createAppointment = (data) => request('/api/appointments', { method: 'POST', body: data })