const DEFAULT_BASE = import.meta.env.VITE_API_BASE || 'http://127.0.0.1:8000/api/v1';
const HEALTH_URL = import.meta.env.VITE_HEALTH_URL || 'http://127.0.0.1:8000/health';

export async function fetchHealth() {
  try {
    const res = await fetch(HEALTH_URL);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return await res.json();
  } catch (err) {
    return { status: 'offline', database: 'disconnected', error: err.message };
  }
}

export async function apiRequest(path, { method = 'GET', body = null, isForm = false } = {}) {
  const url = `${DEFAULT_BASE}${path}`;
  const headers = {};
  let payload = body;

  if (body && !isForm) {
    headers['Content-Type'] = 'application/json';
    payload = JSON.stringify(body);
  }

  const res = await fetch(url, {
    method,
    headers,
    body: payload,
  });

  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const errJson = await res.json();
      detail = errJson.detail || JSON.stringify(errJson);
    } catch {
      detail = await res.text();
    }
    throw new Error(detail || `Request failed (${res.status})`);
  }

  return await res.json();
}
