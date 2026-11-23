// Cuvio API istemcisi. Sayfalar backend ile SADECE bu dosya üzerinden konuşur.
// Endpoint sözleşmesi: cuvio/api/routers/ + cuvio/api/schemas.py

const BASE = '/api';

async function request(path, options = {}) {
  const res = await fetch(BASE + path, options);
  if (!res.ok) {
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
  health: () => request('/health'),
  models: () => request('/models'),
  inputSchema: () => request('/schema/input'),
  datasetSchema: () => request('/schema/dataset'),
  jobs: () => request('/jobs'),

  predict: (customer, model) => request('/predict', json('POST', { customer, model })),
  whatif: (customer, overrides, model) => request('/whatif', json('POST', { customer, overrides, model })),
  predictBatch: (file, model) => {
    const fd = new FormData();
    fd.append('file', file);
    const q = model ? `?model=${model}` : '';
    return request(`/predict/batch${q}`, { method: 'POST', body: fd });
  },
  jobDownloadUrl: (jobId) => `${BASE}/jobs/${jobId}/download`,

  dashboard: (model) => request(`/dashboard/summary${model ? `?model=${model}` : ''}`),
  explainGlobal: (model) => request(`/explain/global${model ? `?model=${model}` : ''}`),
  segments: (model) => request(`/segments${model ? `?model=${model}` : ''}`),
  retention: (model) => request(`/retention/strategies${model ? `?model=${model}` : ''}`),
  metrics: () => request('/metrics'),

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
  datasetJob: (id) => request(`/datasets/${id}/job`),
  activateDataset: (id) => request(`/datasets/${id}/activate`, { method: 'POST' }),
  activateBuiltin: () => request('/datasets/builtin/activate', { method: 'POST' }),
  charts: (id) => request(`/datasets/${id}/charts`),
  datasetSegments: (id, by) => request(`/datasets/${id}/segments?by=${encodeURIComponent(by)}`),
  drivers: (id) => request(`/datasets/${id}/drivers`),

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
