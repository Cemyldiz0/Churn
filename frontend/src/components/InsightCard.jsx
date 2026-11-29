// LLM yorumlama kartı: bir kapsam (executive / customer / segment) için
// backend'den iş diline çevrilmiş özet ister. LLM yoksa şablon özet gelir;
// kaynak rozeti hangisi olduğunu dürüstçe gösterir.
import { useState } from 'react';
import { Sparkles, RefreshCw } from 'lucide-react';
import { api } from '../api';
import { useModel } from '../ModelContext';
import { Card, ErrorBox } from './ui';
import { COLORS, btnPrimary, h3, input } from '../theme';

const SECTION_COLORS = { Summary: COLORS.ink, Özet: COLORS.ink, 'Key drivers': COLORS.high, 'Ana sürücüler': COLORS.high,
  'Recommended actions': COLORS.low, 'Önerilen aksiyonlar': COLORS.low, Caveats: COLORS.slate, Uyarılar: COLORS.slate };

function Section({ title, body }) {
  const lines = body.split('\n').filter(l => l.trim());
  return (
    <div style={{ marginBottom: 12 }}>
      <div style={{ fontSize: 11, fontWeight: 700, textTransform: 'uppercase', letterSpacing: .6, color: SECTION_COLORS[title] || COLORS.ink, marginBottom: 4 }}>{title}</div>
      {lines.map((l, i) => l.trim().startsWith('-') || l.trim().startsWith('•')
        ? <div key={i} style={{ display: 'flex', gap: 6, fontSize: 13, color: '#3A423D', lineHeight: 1.55, marginBottom: 2 }}><span style={{ color: '#9AA19A' }}>•</span><span>{l.replace(/^\s*[-•]\s*/, '')}</span></div>
        : <p key={i} style={{ fontSize: 13, color: '#3A423D', margin: '0 0 4px', lineHeight: 1.55 }}>{l}</p>)}
    </div>
  );
}

export default function InsightCard({ scope, payload = {}, model, title = 'AI interpretation', compact = false }) {
  const { settings } = useModel();
  const [lang, setLang] = useState('en');
  const [res, setRes] = useState(null);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  const run = async () => {
    setBusy(true); setError(null);
    try { setRes(await api.insights(scope, payload, model || settings?.active_model, lang)); } catch (e) { setError(e.message); } finally { setBusy(false); }
  };

  return (
    <Card style={{ background: 'linear-gradient(135deg,#F8F2F6 0%,#E8F1F4 100%)', border: '1px solid #DCCBD8', padding: compact ? 18 : 24 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: res ? 14 : 8, flexWrap: 'wrap', gap: 8 }}>
        <h3 style={{ ...h3, margin: 0, display: 'flex', alignItems: 'center', gap: 8 }}><Sparkles size={16} color={COLORS.purple} />{title}</h3>
        <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
          <select value={lang} onChange={e => setLang(e.target.value)} style={{ ...input, width: 90, padding: '6px 8px' }}><option value="en">English</option><option value="tr">Türkçe</option></select>
          <button onClick={run} disabled={busy} style={{ ...btnPrimary, background: COLORS.purple, padding: '8px 14px' }}>{res ? <RefreshCw size={14} /> : <Sparkles size={14} />}{busy ? 'Thinking…' : res ? 'Regenerate' : 'Generate'}</button>
        </div>
      </div>
      {!res && !error && <p style={{ fontSize: 12, color: COLORS.slate, margin: 0 }}>Translates the model's numbers (probabilities, SHAP drivers, segment profiles, retention matrix) into a plain-language briefing. Uses only the figures shown on this page.</p>}
      {error && <ErrorBox error={error} />}
      {res && (
        <div>
          {Object.entries(res.sections || {}).map(([t, b]) => <Section key={t} title={t} body={b} />)}
          <div style={{ fontSize: 11, color: COLORS.slate, borderTop: '1px solid #E6D3E1', paddingTop: 8, display: 'flex', gap: 12, flexWrap: 'wrap' }}>
            <span style={{ padding: '2px 8px', borderRadius: 10, background: res.source === 'claude' ? '#F1E8EF' : '#F6EBCB', color: res.source === 'claude' ? '#5E3A59' : '#74490B', fontWeight: 600 }}>
              {res.source === 'claude' ? `Claude · ${res.model}` : 'Template fallback (LLM unavailable)'}
            </span>
            {res.usage && <span>{res.usage.input_tokens} in / {res.usage.output_tokens} out tokens</span>}
            {res.cached && <span>cached</span>}
            <span>scope: {res.scope} · model: {res.model}{res.llm?.state === 'error' ? ` · ${res.llm.detail}` : ''}</span>
          </div>
        </div>
      )}
    </Card>
  );
}
