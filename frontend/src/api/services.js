import { request } from './client'
export const getServicePrices = (params) => request('/api/service-prices', { params })