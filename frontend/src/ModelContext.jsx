// Aktif model ve ayarlar tüm sayfalarda ortak. Admin sayfası değiştirir, diğerleri okur.
import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { api } from './api';
import { DEFAULT_RISK_BANDS, TIER_COLORS } from './constants';
import { COLORS } from './theme';

const Ctx = createContext(null);

export function ModelProvider({ children }) {
  const [settings, setSettings] = useState(null);
  const [models, setModels] = useState([]);
  const [health, setHealth] = useState(null);
  const [error, setError] = useState(null);
  const [job, setJobState] = useState(null);            // last list scored on "Score a list": kept while moving between pages

  // The list lives in this browser tab: its id is remembered for the tab's lifetime, so a page reload brings it back.
  const JOB_KEY = 'cuvio.job';
  const setJob = useCallback((j) => {
    setJobState(j);
    try { j ? sessionStorage.setItem(JOB_KEY, j.job_id) : sessionStorage.removeItem(JOB_KEY); } catch { /* storage unavailable */ }
  }, []);
  useEffect(() => {
    let id = null;
    try { id = sessionStorage.getItem(JOB_KEY); } catch { /* storage unavailable */ }
    // no list remembered in this tab: fall back to the list the other pages are currently showing, if any
    const shown = () => api.health().then(h => h.population?.job_id && api.job(h.population.job_id).then(setJobState)).catch(() => {});
    if (id) api.job(id).then(setJobState).catch(() => { try { sessionStorage.removeItem(JOB_KEY); } catch { /* ignore */ } return shown(); });
    else shown();
  }, []);

  const refresh = useCallback(async () => {
    try {
      const h = await api.health();
      setHealth(h); setError(null);
      if (!h.dataset) { setSettings(null); setModels([]); return; }     // henüz model yok: yalnızca veri seti sayfaları çalışır
      const [s, m] = await Promise.all([api.getSettings(), api.models()]);
      setSettings(s); setModels(m);
    } catch (e) { setError(e.message); }
  }, []);

  useEffect(() => { refresh(); }, [refresh]);

  const update = async (body) => { const s = await api.putSettings(body); setSettings(s); await refresh(); return s; };

  const active = models.find(m => m.key === settings?.active_model);
  // Veri setine göre değişen her şey backend'den gelir: hangi modüller anlamlı, risk sınırları, segmentlerin değer kademesi.
  const modules = health?.modules ?? {};
  const riskBands = health?.risk_bands ?? DEFAULT_RISK_BANDS;
  const segmentColor = (name, fallback = COLORS.slate) => TIER_COLORS[health?.segment_tiers?.[name]] ?? fallback;
  // changes whenever the current-customer list changes: pages that show it reload on this key
  const pop = health?.population;
  const popKey = pop ? `${pop.source}:${pop.created_at}:${pop.customers}` : '';
  return <Ctx.Provider value={{ settings, models, active, health, modules, riskBands, segmentColor, popKey, error, refresh, update, job, setJob }}>{children}</Ctx.Provider>;
}

export const useModel = () => useContext(Ctx);
