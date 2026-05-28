const jsonHeaders = { 'Content-Type': 'application/json' }
const apiBaseUrl = import.meta.env.VITE_API_BASE_URL || ''

function apiUrl(path) {
  if (/^https?:\/\//.test(path)) return path
  return `${apiBaseUrl}${path}`
}

async function request(path, options = {}) {
  const response = await fetch(apiUrl(path), {
    headers: options.body ? jsonHeaders : undefined,
    ...options,
  })

  if (!response.ok) {
    let detail = response.statusText
    try {
      const payload = await response.json()
      detail = payload.detail || detail
    } catch {
      // Keep the HTTP status text when the backend returns a non-JSON error.
    }
    throw new Error(detail)
  }

  return response.json()
}

export const getDashboard = () => request('/api/dashboard')
export const getLoop = (loopId = 'LOOP-01') => request(`/api/loop/${loopId}`)
export const getMonitor = () => request('/api/monitor')
export const getConfig = () => request('/api/config')
export const getResults = () => request('/api/results')

export const updateConfig = (config) =>
  request('/api/config', {
    method: 'PUT',
    body: JSON.stringify(config),
  })

export const emergencyStop = (payload = {}) =>
  request('/api/control/emergency-stop', {
    method: 'POST',
    body: JSON.stringify(payload),
  })

export const pauseControl = (payload = {}) =>
  request('/api/control/pause', {
    method: 'POST',
    body: JSON.stringify(payload),
  })

export const resumeControl = (payload = {}) =>
  request('/api/control/resume', {
    method: 'POST',
    body: JSON.stringify(payload),
  })

export const replanControl = (payload = {}) =>
  request('/api/control/replan', {
    method: 'POST',
    body: JSON.stringify(payload),
  })

export const createTask = (payload) =>
  request('/api/tasks', {
    method: 'POST',
    body: JSON.stringify(payload),
  })

export const createEvent = (payload) =>
  request('/api/events', {
    method: 'POST',
    body: JSON.stringify(payload),
  })

export const recoverEvent = (eventId) =>
  request(`/api/events/${eventId}/recover`, {
    method: 'POST',
  })

export function openSimulationSocket(onMessage, onError) {
  const baseUrl = apiBaseUrl || window.location.origin
  const socketUrl = new URL('/ws/simulation', baseUrl)
  socketUrl.protocol = socketUrl.protocol === 'https:' ? 'wss:' : 'ws:'
  const socket = new WebSocket(socketUrl)
  socket.addEventListener('message', (event) => {
    try {
      onMessage(JSON.parse(event.data))
    } catch (error) {
      onError?.(error)
    }
  })
  socket.addEventListener('error', (event) => onError?.(event))
  return socket
}
