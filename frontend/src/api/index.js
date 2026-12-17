async function extractErrorMessage(res) {
  let message = `请求失败 (${res.status})`
  try {
    const data = await res.json()
    if (data?.detail) {
      message = typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail)
    }
  } catch {
    // ignore json parse failure
  }
  return message
}

async function request(url, options = {}) {
  const { body, headers = {}, ...rest } = options
  const init = {
    ...rest,
    headers: { ...headers },
  }

  if (body instanceof FormData) {
    init.body = body
  } else if (body !== undefined) {
    init.headers['Content-Type'] = 'application/json'
    init.body = JSON.stringify(body)
  }

  const res = await fetch(url, init)
  if (!res.ok) {
    throw new Error(await extractErrorMessage(res))
  }

  const contentType = res.headers.get('content-type') || ''
  if (contentType.includes('application/json')) {
    return res.json()
  }
  return res.text()
}

function parseContentDispositionFilename(headerValue) {
  if (!headerValue) return ''
  const utf8Match = headerValue.match(/filename\*=UTF-8''([^;\s]+)/i)
  if (utf8Match?.[1]) {
    try {
      return decodeURIComponent(utf8Match[1])
    } catch {
      // fall through
    }
  }
  const plainMatch = headerValue.match(/filename="?([^";\r\n]+)"?/i)
  return plainMatch?.[1]?.trim() || ''
}

export const api = {
  // Groups
  getGroups: () => request('/api/groups'),
  createGroup: (payload) => request('/api/groups', { method: 'POST', body: payload }),
  updateGroup: (id, payload) => request(`/api/groups/${id}`, { method: 'PUT', body: payload }),
  reorderGroups: (entries) => request('/api/groups/reorder', { method: 'PUT', body: entries }),
  deleteGroup: (id) => request(`/api/groups/${id}`, { method: 'DELETE' }),

  // Items
  getItems: (groupId) =>
    request(groupId !== undefined && groupId !== null ? `/api/items?group_id=${groupId}` : '/api/items'),
  createItem: (payload) => request('/api/items', { method: 'POST', body: payload }),
  updateItem: (id, payload) => request(`/api/items/${id}`, { method: 'PUT', body: payload }),
  deleteItem: (id) => request(`/api/items/${id}`, { method: 'DELETE' }),
  reorderItems: (entries) => request('/api/items/reorder', { method: 'PUT', body: entries }),

  // Settings & Backup
  getSettings: () => request('/api/settings'),
  updateSettings: (payload) => request('/api/settings', { method: 'PUT', body: payload }),
  exportBackup: () => request('/api/backup/export'),
  exportBackupArchive: async () => {
    const res = await fetch('/api/backup/export-archive', { method: 'GET' })
    if (!res.ok) {
      throw new Error(await extractErrorMessage(res))
    }
    const blob = await res.blob()
    const filename = parseContentDispositionFilename(res.headers.get('content-disposition'))
    return { blob, filename }
  },
  importBackup: (payload) => request('/api/backup/import', { method: 'POST', body: payload }),
  importBackupArchive: (file) => {
    const formData = new FormData()
    formData.append('file', file)
    return request('/api/backup/import-archive', { method: 'POST', body: formData })
  },

  // System
  getSystemStatus: (force = false) => request(`/api/system/status${force ? '?force=1' : ''}`),
  probeServices: (force = false) => request(`/api/system/probe${force ? '?force=1' : ''}`),
  fetchIcon: (url) => request('/api/system/fetch-icon', { method: 'POST', body: { url } }),
  uploadIcon: (file) => {
    const formData = new FormData()
    formData.append('file', file)
    return request('/api/system/upload-icon', { method: 'POST', body: formData })
  },
  listWallpapers: () => request('/api/system/wallpapers'),
  uploadWallpaper: (file) => {
    const formData = new FormData()
    formData.append('file', file)
    return request('/api/system/upload-wallpaper', { method: 'POST', body: formData })
  },
  deleteWallpaper: (filename) =>
    request(`/api/system/wallpapers/${encodeURIComponent(filename)}`, { method: 'DELETE' }),
  getOrphanStorage: () => request('/api/system/storage/orphans'),
  cleanupOrphanIcons: () => request('/api/system/storage/cleanup-icons', { method: 'POST' }),
}
