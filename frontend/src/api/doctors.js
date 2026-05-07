import { request } from './client'
export const getDoctors = () => request('/api/doctors')