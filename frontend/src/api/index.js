import axios from 'axios'

const http = axios.create({ baseURL: '/api' })

export const tasks = {
  list: () => http.get('/tasks'),
  add: (source, file) => {
    const formData = new FormData()
    if (source) formData.append('source', source)
    if (file) formData.append('file', file)
    return http.post('/tasks', formData)
  },
  get: (id) => http.get(`/tasks/${id}`),
  remove: (id, deleteFiles = false) => http.delete(`/tasks/${id}`, { params: { delete_files: deleteFiles } }),
  pause: (id) => http.post(`/tasks/${id}/pause`),
  resume: (id) => http.post(`/tasks/${id}/resume`),
  getFiles: (id) => http.get(`/tasks/${id}/files`),
  setFilePriority: (id, fileIndex, priority) => http.put(`/tasks/${id}/files/${fileIndex}/priority`, null, { params: { priority } }),
}

export const settings = {
  get: () => http.get('/settings'),
  update: (data) => http.put('/settings', data),
}

export const stats = {
  get: () => http.get('/stats'),
}

export const system = {
  getInfo: () => http.get('/system-info'),
}

export function createTaskWebSocket(onMessage) {
  const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
  const ws = new WebSocket(`${protocol}//${window.location.host}/ws/tasks`)
  ws.onmessage = (e) => onMessage(JSON.parse(e.data))
  ws.onerror = () => console.error('WebSocket error')
  ws.onclose = () => console.log('WebSocket closed')
  return ws
}
