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
  return <Ctx.Provider value={{ settings, models, active, health, modules, riskBands, segmentColor, error, refresh, update }}>{children}</Ctx.Provider>;
}

export const useModel = () => useContext(Ctx);
