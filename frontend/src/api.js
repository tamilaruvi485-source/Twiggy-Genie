export const BASE = (import.meta.env.VITE_API_URL || 'http://localhost:8000').replace(/\/$/, '')
export const session = {
  get: () => sessionStorage.getItem('token'),
  set: t => sessionStorage.setItem('token', t),
  clear: () => sessionStorage.removeItem('token'),
}
function expired() { session.clear(); location.hash = 'login' }
export async function api(path, method = 'GET', body) {
  const res = await fetch(BASE + path, { method, body: body && JSON.stringify(body),
    headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${session.get()}` } })
  const data = await res.json().catch(() => ({}))
  if (res.status === 401 && session.get()) expired()
  if (!res.ok) throw new Error(data.error?.message || 'Please check the values and try again')
  return data
}
export async function stream(message, onEvent) {
  const res = await fetch(BASE + '/api/chat/stream', { method: 'POST', body: JSON.stringify({ message }),
    headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${session.get()}` } })
  if (res.status === 401) expired()
  if (!res.ok) throw new Error('Genie is unavailable')
  const reader = res.body.getReader(), decoder = new TextDecoder()
  let buffer = '', done = false
  while (true) {
    const chunk = await reader.read()
    if (chunk.done) break
    buffer += decoder.decode(chunk.value, { stream: true })
    const parts = buffer.split('\n\n'); buffer = parts.pop()
    for (const part of parts) {
      const event = JSON.parse(part.slice(6)); onEvent(event)
      if (event.type === 'error') throw new Error(event.message)
      if (event.type === 'done') done = true
    }
  }
  if (!done) throw new Error('Connection lost. Check Orders and Cart before retrying.')
}
