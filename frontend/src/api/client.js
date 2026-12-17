import axios from 'axios';

export const API_BASE_URL =
  import.meta.env.VITE_API_URL || 'http://localhost:8000';

const client = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Attach JWT Bearer token to every outgoing request if present.
client.interceptors.request.use((config) => {
  const token = localStorage.getItem('orbit_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// Automatically clear stale credentials if the backend rejects the token.
client.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      const path = window.location.pathname;
      if (path !== '/login' && path !== '/signup') {
        localStorage.removeItem('orbit_token');
        localStorage.removeItem('orbit_username');
        window.location.href = '/login';
      }
    }
    return Promise.reject(error);
  }
);

export const authAPI = {
  signup: (username, password) =>
    client.post('/signup', { username, password }).then((res) => res.data),
  login: (username, password) =>
    client.post('/login', { username, password }).then((res) => res.data),
};

export const chatAPI = {
  sendQuery: (query) =>
    client.post('/chat', { query }).then((res) => res.data),
  uploadDocument: (file) => {
    const formData = new FormData();
    formData.append('file', file);
    return client
      .post('/upload', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
      .then((res) => res.data);
  },
  getHistory: () =>
    client.get('/history').then((res) => res.data),
  getHealth: () =>
    client.get('/health').then((res) => res.data),
};

export default client;
