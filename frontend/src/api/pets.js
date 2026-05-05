import { request } from './client'
export const getPets = (params) => request('/api/pets', { params })
export const getPet = (id) => request(`/api/pets/${id}`)
export const createPet = (data) => request('/api/pets', { method: 'POST', body: data })