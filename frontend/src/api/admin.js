import { request } from './client'

export const getStatistics = () => request('/api/admin/statistics')

export const createDoctor = (data) =>
  request('/api/admin/doctors', { method: 'POST', body: data })
export const updateDoctor = (id, data) =>
  request(`/api/admin/doctors/${id}`, { method: 'PUT', body: data })

export const createServicePrice = (data) =>
  request('/api/admin/service-prices', { method: 'POST', body: data })
export const updateServicePrice = (id, data) =>
  request(`/api/admin/service-prices/${id}`, { method: 'PUT', body: data })

export const createSalePet = (data) =>
  request('/api/admin/sale-pets', { method: 'POST', body: data })
export const updateSalePet = (id, data) =>
  request(`/api/admin/sale-pets/${id}`, { method: 'PUT', body: data })

export const updateAppointment = (id, data) =>
  request(`/api/admin/appointments/${id}`, { method: 'PUT', body: data })
