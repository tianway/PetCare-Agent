import { useAuthStore } from '../stores/auth'
import router from '../router'

const BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000'

export async function request(path, { method = 'GET', body, params } = {}) {
  const url = new URL(BASE_URL + path)
  if (params) {
    Object.entries(params).forEach(([k, v]) => v != null && url.searchParams.set(k, v))
  }

  const auth = useAuthStore()
  const headers = body ? { 'Content-Type': 'application/json' } : {}
  if (auth.token) headers['Authorization'] = `Bearer ${auth.token}`

  const res = await fetch(url, {
    method,
    headers,
    body: body ? JSON.stringify(body) : undefined,
  })

  if (res.status === 401) {
    auth.clear()
    const currentPath = router.currentRoute.value.path
    if (currentPath.startsWith('/admin') && currentPath !== '/admin/login') {
      router.push({ path: '/admin/login', query: { redirect: router.currentRoute.value.fullPath } })
    }
    const detail = await res.text()
    throw new Error(`401 未登录或登录已过期: ${detail}`)
  }

  if (!res.ok) {
    const detail = await res.text()
    throw new Error(`${method} ${path} ${res.status}: ${detail}`)
  }
  return res.json()
}
