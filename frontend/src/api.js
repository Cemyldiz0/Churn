// Cuvio API istemcisi. Sayfalar backend ile SADECE bu dosya üzerinden konuşur.
// Endpoint sözleşmesi: cuvio/api/routers/ + cuvio/schemas/api.py

const BASE = '/api';
export const UNAUTHORIZED_EVENT = 'cuvio:unauthorized';

async function request(path, options = {}) {
  const res = await fetch(BASE + path, options);
  if (!res.ok) {
    // session missing or expired: the app shell listens for this and shows the sign-in screen
    if (res.status === 401 && !path.startsWith('/auth/')) window.dispatchEvent(new Event(UNAUTHORIZED_EVENT));
    let detail = res.statusText;
    try { detail = (await res.json()).detail ?? detail; } catch { /* body yok */ }
    throw new Error(`${res.status}: ${detail}`);
  }
  return res.json();
}

const json = (method, body) => ({
  method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
});

export const api = {
  // Oturum: { required, authenticated, user }. Çerezi sunucu yazar (HttpOnly).
  me: () => request('/auth/me'),
  login: (username, password) => request('/auth/login', json('POST', { username, password })),
  logout: () => request('/auth/logout', { method: 'POST' }),

  health: () => request('/health'),
  models: () => request('/models'),
  inputSchema: () => request('/schema/input'),

  predict: (customer, model) => request('/predict', json('POST', { customer, model })),
  whatif: (customer, overrides, model) => request('/whatif', json('POST', { customer, overrides, model })),
  predictBatch: (file, useAsCurrent = false, model) => {
    const fd = new FormData();
    fd.append('file', file);
    const q = new URLSearchParams({ use_as_current: useAsCurrent, ...(model ? { model } : {}) });
    return request(`/predict/batch?${q}`, { method: 'POST', body: fd });
  },
  customer: (id, jobId, model) => request(`/customers/${encodeURIComponent(id)}?${new URLSearchParams({ ...(jobId ? { job_id: jobId } : {}), ...(model ? { model } : {}) })}`),
  job: (jobId) => request(`/jobs/${jobId}`),
  showJobEverywhere: (jobId, on) => request(`/jobs/${jobId}/current?on=${on}`, { method: 'PUT' }),
  discardJob: (jobId) => request(`/jobs/${jobId}`, { method: 'DELETE' }),
  jobDownloadUrl: (jobId) => `${BASE}/jobs/${jobId}/download`,

  dashboard: (model) => request(`/dashboard/summary${model ? `?model=${model}` : ''}`),
  explainGlobal: (model) => request(`/explain/global${model ? `?model=${model}` : ''}`),
  segments: (model) => request(`/segments${model ? `?model=${model}` : ''}`),
  retention: (model) => request(`/retention/strategies${model ? `?model=${model}` : ''}`),
  metrics: () => request('/metrics'),
  backtest: (model) => request(`/backtest${model ? `?model=${model}` : ''}`),
  resetPopulation: () => request('/population', { method: 'DELETE' }),

  optimizeThreshold: (fp_cost, fn_cost, model) => request('/optimize/threshold', json('POST', { fp_cost, fn_cost, model })),
  insights: (scope, payload, model, language = 'en') => request('/insights', json('POST', { scope, payload, model, language })),

  // Veri setleri: yükleme → manifest → eğitim → grafikler
  datasets: () => request('/datasets'),
  ontology: () => request('/ontology'),
  uploadDataset: (file, target, llm = true) => {
    const fd = new FormData();
    fd.append('file', file); fd.append('llm', llm ? 'true' : 'false');
    if (target) fd.append('target', target);
    return request('/datasets', { method: 'POST', body: fd });
  },
  deleteDataset: (id) => request(`/datasets/${id}`, { method: 'DELETE' }),
  manifest: (id) => request(`/datasets/${id}/manifest`),
  editManifest: (id, columns) => request(`/datasets/${id}/manifest`, json('PUT', { columns })),
  approveManifest: (id) => request(`/datasets/${id}/manifest/approve`, { method: 'POST' }),
  analyzeDataset: (id, target) => request(`/datasets/${id}/analyze${target ? `?target=${encodeURIComponent(target)}` : ''}`, { method: 'POST' }),
  trainDataset: (id, opts = {}) => request(`/datasets/${id}/train`, json('POST', opts)),
  activateDataset: (id) => request(`/datasets/${id}/activate`, { method: 'POST' }),
  activateBuiltin: () => request('/datasets/builtin/activate', { method: 'POST' }),
  charts: (id) => request(`/datasets/${id}/charts`),

  getSettings: () => request('/settings'),
  putSettings: (body) => request('/settings', json('PUT', body)),
};

// Küçük React yardımcıları
import { useEffect, useState } from 'react';

/** Bir API çağrısını yükle; { data, error, loading, reload } döndür. */
export function useApi(fn, deps = []) {
  const [state, setState] = useState({ data: null, error: null, loading: true });
  const [tick, setTick] = useState(0);
  useEffect(() => {
    let alive = true;
    setState(s => ({ ...s, loading: true, error: null }));
    fn().then(data => alive && setState({ data, error: null, loading: false }))
        .catch(error => alive && setState({ data: null, error: error.message, loading: false }));
    return () => { alive = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, tick]);
  return { ...state, reload: () => setTick(t => t + 1) };
}
