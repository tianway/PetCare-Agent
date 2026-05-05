import { request } from './client'
export const getSalePets = (params) => request('/api/sale-pets', { params })