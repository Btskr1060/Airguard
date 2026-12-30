let cachedCsrf = null;

async function ensureCsrfToken(force = false) {
  if (cachedCsrf && !force) {
    return cachedCsrf;
  }
  const response = await fetch('/api/csrf', { credentials: 'include' });
  const data = await response.json().catch(() => ({}));
  if (!response.ok || !data.csrfToken) {
    throw new Error(data.error || 'Could not retrieve security token.');
  }
  cachedCsrf = data.csrfToken;
  return cachedCsrf;
}

export async function apiGet(path) {
  const response = await fetch(path, { credentials: 'include' });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const err = new Error(data.error || `Request failed (${response.status})`);
    err.status = response.status;
    throw err;
  }
  return data;
}

export async function apiPostJson(path, body = {}) {
  const token = await ensureCsrfToken();
  const response = await fetch(path, {
    method: 'POST',
    credentials: 'include',
    headers: {
      'Content-Type': 'application/json',
      'X-CSRFToken': token,
    },
    body: JSON.stringify(body),
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const err = new Error(data.error || `Request failed (${response.status})`);
    err.status = response.status;
    if (response.status === 400) {
      cachedCsrf = null;
    }
    throw err;
  }
  return data;
}

export async function apiPostForm(path, formData) {
  const token = await ensureCsrfToken();
  const response = await fetch(path, {
    method: 'POST',
    credentials: 'include',
    headers: {
      'X-CSRFToken': token,
    },
    body: formData,
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const err = new Error(data.error || `Request failed (${response.status})`);
    err.status = response.status;
    if (response.status === 400) {
      cachedCsrf = null;
    }
    throw err;
  }
  return data;
}

export function clearCsrfCache() {
  cachedCsrf = null;
}
