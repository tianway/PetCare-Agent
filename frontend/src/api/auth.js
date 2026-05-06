import { request } from './client'

export const login = (username, password) =>
  request('/api/auth/login', { method: 'POST', body: { username, password } })

export const fetchMe = () => request('/api/auth/me')
