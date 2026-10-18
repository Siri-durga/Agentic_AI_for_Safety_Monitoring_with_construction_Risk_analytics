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
}, (error) => {
  return Promise.reject(error);
});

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

// Auth Endpoints
export const authApi = {
  login: (data) => apiClient.post('/api/auth/login', data),
  register: (data) => apiClient.post('/api/auth/register', data),
  getMe: () => apiClient.get('/api/auth/me'),
};

// Projects Endpoints
export const projectsApi = {
  list: () => apiClient.get('/api/projects'),
  create: (data) => apiClient.post('/api/projects', data),
  get: (id) => apiClient.get(`/api/projects/${id}`),
  update: (id, data) => apiClient.patch(`/api/projects/${id}`, data),
  delete: (id) => apiClient.delete(`/api/projects/${id}`),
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

// Dashboard Endpoints
export const dashboardApi = {
  getSummary: () => apiClient.get('/api/dashboard/summary'),
};

// Alerts Endpoints
export const alertsApi = {
  list: () => apiClient.get('/api/alerts'),
  markRead: (id) => apiClient.patch(`/api/alerts/${id}/read`),
};

// Benchmarks Endpoints
export const benchmarksApi = {
  getOsha: () => apiClient.get('/api/benchmarks/osha'),
};

// Agent Endpoints
export const agentApi = {
  listRuns: (params) => apiClient.get('/api/agent/runs', { params }),
  runAgent: (projectId) => apiClient.post(`/api/agent/run/${projectId}`),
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

