const BASE_URL = ''

function buildQueryString(params) {
  const searchParams = new URLSearchParams()
  Object.entries(params).forEach(([key, value]) => {
    // 跳过 undefined、null、空字符串
    if (value === undefined || value === null || value === '') {
      return
    }
    searchParams.append(key, value)
  })
  return searchParams.toString()
}

async function request(path, options = {}) {
  const token = localStorage.getItem('token')
  const headers = {
    'Content-Type': 'application/json',
    ...options.headers,
  }
  if (token) {
    headers['Authorization'] = `Bearer ${token}`
  }

  const response = await fetch(`${BASE_URL}${path}`, {
    ...options,
    headers,
  })

  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: 'Request failed' }))
    throw new Error(error.detail || 'Request failed')
  }

  return response.json()
}

export const api = {
  // Auth
  login: (username, password) =>
    request('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ username, password }),
    }),

  getMe: () => request('/api/auth/me'),

  // Worklogs
  getWorklogSummary: (params) => {
    const query = buildQueryString(params)
    return request(`/api/worklogs/summary?${query}`)
  },

  getWorklogDetail: (params) => {
    const query = buildQueryString(params)
    return request(`/api/worklogs/detail?${query}`)
  },

  // Employees
  getEmployees: (params) => {
    const query = buildQueryString(params)
    return request(`/api/employees?${query}`)
  },

  // Tasks
  getTasks: (params) => {
    const query = buildQueryString(params)
    return request(`/api/tasks?${query}`)
  },

  // Export
  exportHours: (params) => {
    const query = buildQueryString(params)
    const token = localStorage.getItem('token')
    window.open(`/api/export/hours?${query}&token=${token}`, '_blank')
  },

  // Performance
  getPerformanceReport: (params) => {
    const query = buildQueryString(params)
    return request(`/api/performance/report?${query}`)
  },

  exportPerformance: (params) => {
    const query = buildQueryString(params)
    const token = localStorage.getItem('token')
    window.open(`/api/performance/export?${query}&token=${token}`, '_blank')
  },

  // Chat Conversations
  getConversations: () =>
    request('/api/chat/conversations'),

  getConversationMessages: (sessionId) =>
    request(`/api/chat/conversations/${sessionId}/messages`),

  deleteConversation: (sessionId) =>
    request(`/api/chat/conversations/${sessionId}`, {
      method: 'DELETE',
    }),

  renameConversation: (sessionId, title) =>
    request(`/api/chat/conversations/${sessionId}`, {
      method: 'PATCH',
      body: JSON.stringify({ title }),
    }),

  // Feedback
  submitFeedback: (data) =>
    request('/api/feedback', {
      method: 'POST',
      body: JSON.stringify(data),
    }),

  getMyFeedbacks: (params) => {
    const query = buildQueryString(params)
    return request(`/api/feedback/mine?${query}`)
  },

  getAllFeedbacks: (params) => {
    const query = buildQueryString(params)
    return request(`/api/feedback?${query}`)
  },

  getFeedbackStats: () =>
    request('/api/feedback/stats'),

  updateFeedbackStatus: (id, status) =>
    request(`/api/feedback/${id}/status`, {
      method: 'PATCH',
      body: JSON.stringify({ status }),
    }),

  deleteFeedback: (id) =>
    request(`/api/feedback/${id}`, {
      method: 'DELETE',
    }),

  // User Management (admin only)
  getAdminUsers: (params) => {
    const query = buildQueryString(params)
    return request(`/api/auth/admin/users?${query}`)
  },

  getAdminUser: (id) =>
    request(`/api/auth/admin/users/${id}`),

  createAdminUser: (data) =>
    request('/api/auth/admin/users', {
      method: 'POST',
      body: JSON.stringify(data),
    }),

  updateAdminUser: (id, data) =>
    request(`/api/auth/admin/users/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(data),
    }),

  deleteAdminUser: (id) =>
    request(`/api/auth/admin/users/${id}`, {
      method: 'DELETE',
    }),

  resetAdminUserPassword: (id, newPassword) =>
    request(`/api/auth/admin/users/${id}/reset-password`, {
      method: 'POST',
      body: JSON.stringify({ new_password: newPassword }),
    }),
}
