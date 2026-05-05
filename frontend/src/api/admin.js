import { request } from './client'
export const getStatistics = () => request('/api/admin/statistics')