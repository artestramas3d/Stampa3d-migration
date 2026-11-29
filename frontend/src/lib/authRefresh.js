import axios from 'axios';

const SKIP = ['/auth/login', '/auth/register', '/auth/refresh', '/auth/logout'];
let refreshing = null;

export function attachRefreshInterceptor(instance) {
  instance.interceptors.response.use(undefined, async (error) => {
    const cfg = error.config;
    const url = cfg?.url || '';
    const hasSession = document.cookie.split('; ').some(c => c.startsWith('has_session='));
    if (error.response?.status !== 401 || !cfg || cfg._retried || !hasSession || SKIP.some(p => url.includes(p))) throw error;
    cfg._retried = true;
    refreshing = refreshing || axios.post('/api/auth/refresh', {}, { withCredentials: true }).finally(() => { refreshing = null; });
    try { await refreshing; } catch { throw error; }
    return instance(cfg);
  });
}

attachRefreshInterceptor(axios);
