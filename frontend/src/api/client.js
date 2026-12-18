import axios from 'axios';

const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000';

export const apiClient = axios.create({
  baseURL: API_BASE,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Attach JWT token to requests
apiClient.interceptors.request.use((config) => {
  const token = localStorage.getItem('token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
}, (error) => Promise.reject(error));

// Intercept 401 Unauthorized responses and redirect to login
apiClient.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response && error.response.status === 401) {
      const currentPath = window.location.pathname;
      if (currentPath !== '/login' && currentPath !== '/register' && currentPath !== '/') {
        localStorage.removeItem('token');
        localStorage.removeItem('user');
        window.location.href = '/login';
      }
    }
    return Promise.reject(error);
  }
);

function triggerBlobDownload(blobData, filename) {
  const url = window.URL.createObjectURL(new Blob([blobData], { type: 'application/pdf' }));
  const link = document.createElement('a');
  link.href = url;
  link.setAttribute('download', filename);
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.URL.revokeObjectURL(url);
}

// Auth & RBAC Endpoints
export const authApi = {
  login: (data) => apiClient.post('/api/auth/login', data),
  register: (data) => apiClient.post('/api/auth/register', data),
  getMe: () => apiClient.get('/api/auth/me'),
  listUsers: () => apiClient.get('/api/auth/users'),
  updateUserRole: (userId, data) => apiClient.patch(`/api/auth/users/${userId}/role`, data),
};

// Projects Endpoints
export const projectsApi = {
  list: () => apiClient.get('/api/projects'),
  create: (data) => apiClient.post('/api/projects', data),
  get: (id) => apiClient.get(`/api/projects/${id}`),
  update: (id, data) => apiClient.patch(`/api/projects/${id}`, data),
  delete: (id) => apiClient.delete(`/api/projects/${id}`),
  listMembers: (id) => apiClient.get(`/api/projects/${id}/members`),
  addMember: (id, data) => apiClient.post(`/api/projects/${id}/members`, data),
};

// Hazards Endpoints
export const hazardsApi = {
  list: (params) => apiClient.get('/api/hazards', { params }),
  create: (data) => apiClient.post('/api/hazards', data),
  update: (id, data) => apiClient.patch(`/api/hazards/${id}`, data),
  delete: (id) => apiClient.delete(`/api/hazards/${id}`),
};

// Incidents Endpoints
export const incidentsApi = {
  list: (params) => apiClient.get('/api/incidents', { params }),
  create: (data) => apiClient.post('/api/incidents', data),
  update: (id, data) => apiClient.patch(`/api/incidents/${id}`, data),
};

// Observations Endpoints
export const observationsApi = {
  list: (params) => apiClient.get('/api/observations', { params }),
  create: (data) => apiClient.post('/api/observations', data),
};

// Images & Vision Endpoints
export const imagesApi = {
  list: (projectId) => apiClient.get(`/api/projects/${projectId}/images`),
  upload: (projectId, formData) => apiClient.post(`/api/projects/${projectId}/images`, formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  }),
};

// Dashboard & Command Center Endpoints
export const dashboardApi = {
  getSummary: () => apiClient.get('/api/dashboard/summary'),
  getCommandCenter: (params) => apiClient.get('/api/dashboard/command-center', { params }),
};

// Alerts Endpoints
export const alertsApi = {
  list: (params) => apiClient.get('/api/alerts', { params }),
  get: (id) => apiClient.get(`/api/alerts/${id}`),
  markRead: (id) => apiClient.patch(`/api/alerts/${id}/read`),
  acknowledge: (id, data) => apiClient.patch(`/api/alerts/${id}/acknowledge`, data),
  resolve: (id, data) => apiClient.patch(`/api/alerts/${id}/resolve`, data),
  getHistory: (params) => apiClient.get('/api/alerts/history', { params }),
};

// Safety Events & Traceability Endpoints
export const safetyEventsApi = {
  list: (params) => apiClient.get('/api/safety-events', { params }),
  create: (data) => apiClient.post('/api/safety-events', data),
  getCategories: () => apiClient.get('/api/safety-events/categories'),
  get: (id) => apiClient.get(`/api/safety-events/${id}`),
  getDetails: (id) => apiClient.get(`/api/safety-events/${id}/details`),
  getHistory: (id) => apiClient.get(`/api/safety-events/${id}/history`),
  resolve: (id, data) => apiClient.patch(`/api/safety-events/${id}/resolve`, data),
};

// Worker Safety Analytics Endpoints
export const safetyAnalyticsApi = {
  getAnalytics: (params) => apiClient.get('/api/safety-analytics', { params }),
  getNoAlerts: (params) => apiClient.get('/api/safety-analytics/no-alerts', { params }),
};

// Benchmarks Endpoints
export const benchmarksApi = {
  getOsha: () => apiClient.get('/api/benchmarks/osha'),
};

// Legacy + Multi-Agent Endpoints
export const agentApi = {
  listRuns: (params) => apiClient.get('/api/agent/runs', { params }),
  runAgent: (projectId) => apiClient.post(`/api/agent/run/${projectId}`),
};

export const agentsMultiApi = {
  getOverview: (params) => apiClient.get('/api/agents/overview', { params }),
  getDashboard: (agentName, params) => apiClient.get(`/api/agents/${agentName}/dashboard`, { params }),
  runAgent: (agentName, projectId, params) => apiClient.post(`/api/agents/${agentName}/run/${projectId}`, null, { params }),
  retryAgent: (agentName, projectId, params) => apiClient.post(`/api/agents/${agentName}/retry/${projectId}`, null, { params }),
  orchestrate: (projectId, params) => apiClient.post(`/api/agents/orchestrate/${projectId}`, null, { params }),
};

export const complianceApi = {
  list: (params) => apiClient.get('/api/compliance', { params }),
};

export const insuranceApi = {
  list: (params) => apiClient.get('/api/insurance', { params }),
};

export const recommendationsApi = {
  list: (params) => apiClient.get('/api/recommendations', { params }),
};

export const correctiveActionsApi = {
  list: (params) => apiClient.get('/api/corrective-actions', { params }),
  update: (id, data) => apiClient.patch(`/api/corrective-actions/${id}`, data),
};

// PDF Reports Endpoints
export const reportsApi = {
  list: (params) => apiClient.get('/api/reports', { params }),
  checkReadiness: (eventId) => apiClient.get(`/api/reports/event/${eventId}/readiness`),
  generateEvent: (eventId) => apiClient.post(`/api/reports/event/${eventId}`),
  downloadEventPdf: async (eventId, regenerate = true) => {
    const res = await apiClient.get(`/api/reports/event/${eventId}/download`, {
      params: { regenerate },
      responseType: 'blob',
    });
    triggerBlobDownload(res.data, `BuildSure_Insurance_Report_${eventId}.pdf`);
  },
  downloadProjectPdf: async (projectId, regenerate = true) => {
    const res = await apiClient.get(`/api/reports/project/${projectId}/download`, {
      params: { regenerate },
      responseType: 'blob',
    });
    triggerBlobDownload(res.data, `BuildSure_Project_${projectId}_Risk_Report.pdf`);
  },
  downloadByUid: async (reportUid) => {
    const res = await apiClient.get(`/api/reports/${reportUid}/download`, {
      responseType: 'blob',
    });
    triggerBlobDownload(res.data, `BuildSure_Report_${reportUid}.pdf`);
  },
};

// AI Vision Endpoints
export const visionApi = {
  getModelInfo: () => apiClient.get('/api/vision/model-info'),
  predict: (formData) => apiClient.post('/api/vision/predict', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  }),
  saveHardExample: (formData) => apiClient.post('/api/vision/hard-examples', formData),
  getHistory: (params) => apiClient.get('/api/vision/history', { params }),
  getAnalysis: (id) => apiClient.get(`/api/vision/${id}`),
};

// Health Check Endpoint
export const healthApi = {
  check: () => apiClient.get('/api/health'),
};
