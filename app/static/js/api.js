const cache = new Map();

export async function fetchApi(path, { force = false } = {}) {
  if (!force && cache.has(path)) {
    return cache.get(path);
  }
  const resp = await fetch(path, { headers: { Accept: 'application/json' } });
  const data = await resp.json().catch(() => ({}));
  if (resp.status === 503 && data.error === 'database_not_ready') {
    const res = {
      ok: false,
      awaitingData: true,
      detail: data.detail || 'Run python analysis/run_all.py first.',
      reproduceCommand: data.reproduce_command || 'python analysis/run_all.py',
    };
    cache.set(path, res);
    return res;
  }
  if (!resp.ok) {
    return {
      ok: false,
      awaitingData: false,
      detail: data.detail || `HTTP ${resp.status}`,
      reproduceCommand: 'python analysis/run_all.py',
    };
  }
  const res = { ok: true, awaitingData: false, data };
  cache.set(path, res);
  return res;
}

export function clearApiCache() {
  cache.clear();
}
