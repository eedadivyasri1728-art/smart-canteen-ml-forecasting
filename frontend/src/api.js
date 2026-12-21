const API_BASE = import.meta.env.VITE_API_BASE_URL || '';
let csrfToken = '';

async function fetchCsrfToken() {
  const response = await fetch(`${API_BASE}/api/v1/csrf`, { credentials: 'include' });
  const result = await response.json().catch(() => ({}));
  csrfToken = result.data?.csrf_token || '';
}

async function request(path, options = {}, retried = false) {
  const mutating = options.method && options.method !== 'GET';
  if (mutating && !csrfToken) await fetchCsrfToken();
  const response = await fetch(`${API_BASE}/api/v1${path}`, {
    ...options,
    credentials: 'include',
    headers: { 'Content-Type': 'application/json', ...(mutating ? { 'X-CSRFToken': csrfToken } : {}) },
  });
  const result = await response.json().catch(() => null);
  const code = result?.error?.code;
  if (code === 'CSRF_FAILED' && !retried) {
    csrfToken = '';
    return request(path, options, true);
  }
  if (code === 'AUTH_REQUIRED') window.dispatchEvent(new Event('session-expired'));
  if (!response.ok || !result) throw new Error(result?.error?.message || 'Something went wrong. Please try again.');
  return result.data;
}

const send = (method, path, body) => request(path, { method, body: body && JSON.stringify(body) });

export const api = {
  me: () => request('/me'),
  login: (payload) => send('POST', '/auth/login', payload),
  register: (payload) => send('POST', '/auth/register', payload),
  logout: () => send('POST', '/auth/logout'),
  menu: (date) => request(`/menu?date=${date}`),
  slots: (date) => request(`/slots?date=${date}`),
  reservations: () => request('/reservations'),
  reserve: (payload) => send('POST', '/reservations', payload),
  cancel: (id) => send('POST', `/reservations/${id}/cancel`),
  overview: (date) => request(`/admin/overview?date=${date}`),
  forecast: (date) => request(`/admin/forecast?date=${date}`),
  menuInsight: (date) => request(`/assistant/menu-insight?date=${date}`),
  adminMeals: () => request('/admin/meals'),
  saveMeal: (meal) => send(meal.id ? 'PUT' : 'POST', meal.id ? `/admin/meals/${meal.id}` : '/admin/meals', meal),
  adminMenu: (date) => request(`/admin/menu?date=${date}`),
  saveMenu: (payload) => send('PUT', '/admin/menu', payload),
  adminSlots: () => request('/admin/slots'),
  addSlot: (slot) => send('POST', '/admin/slots', slot),
  saveSlot: (slot) => send('PUT', `/admin/slots/${slot.id}`, slot),
  adminReservations: (date) => request(`/admin/reservations?date=${date}`),
  collect: (id) => send('POST', `/admin/reservations/${id}/collect`),
};
