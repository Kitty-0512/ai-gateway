import { ref } from 'vue'

export const role = ref(null)
let checked = false

export async function refreshAuth() {
  try {
    const response = await fetch('/api/auth/me')
    role.value = response.ok ? (await response.json()).role : null
  } catch { role.value = null }
  checked = true
  return role.value
}

export async function ensureAuth() {
  return checked ? role.value : refreshAuth()
}

export async function login(selectedRole, password) {
  const response = await fetch('/api/auth/login', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ role: selectedRole, password }) })
  if (!response.ok) {
    const data = await response.json().catch(() => ({}))
    throw new Error(data.detail || '登录失败')
  }
  role.value = (await response.json()).role
  checked = true
}

export async function logout() {
  await fetch('/api/auth/logout', { method: 'POST' })
  role.value = null
  checked = true
}
