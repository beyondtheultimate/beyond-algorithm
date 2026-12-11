// Same-origin-independent API client. Access tokens live only in this page's memory.
const API_BASE = (() => {
  const configured = String(window.BA_API_BASE || '').trim();
  if (configured) return configured.replace(/\/+$/, '').replace(/\/api\/v1$/i, '') + '/api/v1';
  const host = window.location.hostname;
  if (host === 'localhost' || host === '127.0.0.1') return `${window.location.protocol}//${host}:8000/api/v1`;
  return 'https://beyond-algorithm.onrender.com/api/v1';
})();
const Api = (() => {
  let accessToken = null;
  let currentUser = null;
  let refreshPending = null;
  let ready = false;

  const detailText = body => {
    const d = body?.detail ?? body?.message ?? 'The request could not be completed.';
    return Array.isArray(d) ? d.map(x => x.msg || String(x)).join(' ') : String(d);
  };
  async function fetchJson(path, options = {}, token = accessToken) {
    const headers = new Headers(options.headers || {});
    if (options.body !== undefined && !(options.body instanceof FormData)) headers.set('Content-Type', 'application/json');
    if (token) headers.set('Authorization', `Bearer ${token}`);
    const response = await fetch(`${API_BASE}${path}`, {
      ...options, headers, credentials: 'include',
      body: options.body !== undefined && !(options.body instanceof FormData) && typeof options.body !== 'string' ? JSON.stringify(options.body) : options.body
    });
    if (response.status === 204) return null;
    const type = response.headers.get('content-type') || '';
    const body = type.includes('application/json') ? await response.json() : await response.text();
    if (!response.ok) {
      const error = new Error(typeof body === 'object' ? detailText(body) : body || `Request failed (${response.status})`);
      error.status = response.status;
      throw error;
    }
    return body;
  }
  async function refresh() {
    if (!refreshPending) refreshPending = (async () => {
      try {
        const result = await fetchJson('/auth/refresh', { method: 'POST' }, null);
        accessToken = result.access_token;
        currentUser = result.user;
        return true;
      } catch {
        accessToken = null; currentUser = null;
        return false;
      } finally { refreshPending = null; }
    })();
    return refreshPending;
  }
  async function request(path, options = {}) {
    try { return await fetchJson(path, options); }
    catch (error) {
      const authRoute = path.startsWith('/auth/login') || path.startsWith('/auth/signup') || path.startsWith('/auth/refresh');
      if (error.status === 401 && !authRoute && await refresh()) return fetchJson(path, options);
      if (error.status === 401 && !authRoute) {
        accessToken = null; currentUser = null;
        window.dispatchEvent(new Event('ba:session-expired'));
      }
      throw error;
    }
  }
  async function authenticate(path, payload) {
    const result = await fetchJson(path, { method: 'POST', body: payload }, null);
    accessToken = result.access_token; currentUser = result.user;
    ready = true;
    return currentUser;
  }
  async function bootstrap() {
    if (await refresh()) {
      try { currentUser = await request('/auth/me'); }
      catch { currentUser = null; accessToken = null; }
    }
    ready = true;
    return currentUser;
  }
  async function signOut() {
    try { await fetchJson('/auth/logout', { method: 'POST' }, accessToken); } catch {}
    finally { accessToken = null; currentUser = null; ready = true; }
  }
  return {
    baseUrl: API_BASE,
    get ready() { return ready; },
    get user() { return currentUser; },
    request, get: path => request(path),
    post: (path, body = {}) => request(path, { method: 'POST', body }),
    patch: (path, body) => request(path, { method: 'PATCH', body }),
    del: path => request(path, { method: 'DELETE' }),
    bootstrap,
    signIn: ({ email, password }) => authenticate('/auth/login', { email, password }),
    signUp: ({ name, email, password, role, school, code }) => authenticate('/auth/signup', {
      name, email, password, role, institution: school || null, classroom_code: code || null
    }),
    signOut,
    me: () => request('/auth/me'),
    forgotPassword: email => Api.post('/auth/password-reset/request', { email }),
    resetPassword: (token, password) => Api.post('/auth/password-reset/complete', { token, password }),
    setUser(user) { currentUser = user; },
    clear() { accessToken = null; currentUser = null; }
  };
})();

const AUTH = {
  current: () => Api.user,
  signIn: details => Api.signIn(details),
  signUp: details => Api.signUp(details),
  signOut: () => Api.signOut()
};
