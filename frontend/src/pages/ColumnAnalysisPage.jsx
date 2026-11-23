// Kolon Analizi: charts yanıtındaki HER tanım için bir kart (39 kolon → 39 kart). Rol filtresi + "en güçlü sinyal" sıralaması.
import { useMemo, useState } from 'react';
import { AlertTriangle } from 'lucide-react';
import { api, useApi } from '../api';
import { Card, ErrorBox, Loading, PageHeader, Tabs } from '../components/ui';
import ColumnChart from '../components/ColumnChart';
import { COLORS, input, num, pct } from '../theme';

const NOTE = { id: 'Identifier – not charted, not used by the model.', leakage: 'Leakage – reveals the answer, excluded from the model.',
  ignore: 'Excluded from the model.', text: 'Free text – not charted yet.' };

function Signal({ s }) {
  if (s?.strength == null) return null;
  const c = s.strength >= 0.5 ? COLORS.high : s.strength >= 0.15 ? COLORS.medium : '#94A3B8';
  return <span title={`How well this column alone separates churners (single-column AUC ${s.auc})`} style={{ display: 'inline-flex', alignItems: 'center', gap: 5, fontSize: 11, color: '#475569' }}>
    <span style={{ width: 36, height: 5, background: '#E2E8F0', borderRadius: 3, overflow: 'hidden' }}><span style={{ display: 'block', width: `${s.strength * 100}%`, height: '100%', background: c }} /></span>signal {Math.round(s.strength * 100)}</span>;
}

export default function ColumnAnalysisPage({ datasetId }) {
  const res = useApi(() => (datasetId ? api.charts(datasetId) : Promise.resolve(null)), [datasetId]);
  const [role, setRole] = useState('All'); const [sort, setSort] = useState('signal'); const [q, setQ] = useState('');
  const charts = res.data?.charts || [];
  const shown = useMemo(() => {
    const f = charts.filter(c => (role === 'All' || c.role === role) && (c.column + c.label).toLowerCase().includes(q.toLowerCase()));
    return sort === 'signal' ? [...f].sort((a, b) => (b.signal.strength ?? -1) - (a.signal.strength ?? -1)) : sort === 'name' ? [...f].sort((a, b) => a.label.localeCompare(b.label)) : f;
  }, [charts, role, sort, q]);

  if (!datasetId) return <><PageHeader title="Column analysis" /><Card><p style={{ fontSize: 13, color: COLORS.slate, margin: 0 }}>Pick or upload a dataset on the Datasets page first.</p></Card></>;
  if (res.error) return <ErrorBox error={res.error} />;
  if (res.loading || !res.data) return <Loading text="Building one chart per column…" />;
  const d = res.data;

  return (
    <div>
      <PageHeader title="Column analysis" subtitle={`${d.dataset_id} · ${num(d.rows)} customers · overall churn ${pct(d.base_rate)} · ${charts.length} columns, one card each${d.manifest_status !== 'approved' ? ' · manifest is still a draft' : ''}`}
        right={<div style={{ display: 'flex', gap: 8 }}>
          <input style={{ ...input, width: 180 }} placeholder="Search column…" value={q} onChange={e => setQ(e.target.value)} />
          <select style={{ ...input, width: 190 }} value={sort} onChange={e => setSort(e.target.value)}>
            <option value="signal">Strongest signal first</option><option value="file">Original column order</option><option value="name">Name A–Z</option></select></div>} />
      <div style={{ marginBottom: 16 }}><Tabs options={['All', ...Object.keys(d.role_counts)]} value={role} onChange={setRole} /></div>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(330px, 1fr))', gap: 16, alignItems: 'start' }}>
        {shown.map(c => (
          <Card key={c.column} style={{ padding: 16, opacity: c.use_in_model || c.role === 'target' ? 1 : 0.8 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8, alignItems: 'flex-start' }}>
              <div style={{ minWidth: 0 }}><div style={{ fontSize: 14, fontWeight: 700, color: COLORS.ink }}>{c.label}</div>
                <div style={{ fontSize: 11, color: '#94A3B8', wordBreak: 'break-all' }}>{c.column}</div></div>
              <Signal s={c.signal} />
            </div>
            <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', margin: '8px 0 10px' }}>
              <span style={{ padding: '2px 8px', borderRadius: 10, fontSize: 10, fontWeight: 700, background: '#EFF6FF', color: '#1D4ED8' }}>{c.role}</span>
              {c.family && <span style={{ padding: '2px 8px', borderRadius: 10, fontSize: 10, fontWeight: 600, background: '#F5F3FF', color: '#6D28D9' }}>{d.families[c.family]}</span>}
              {c.standardized && <span style={{ padding: '2px 8px', borderRadius: 10, fontSize: 10, background: '#F1F5F9', color: '#64748B' }}>z-scored</span>}
              {!c.use_in_model && c.role !== 'target' && <span style={{ padding: '2px 8px', borderRadius: 10, fontSize: 10, background: '#F1F5F9', color: '#64748B' }}>not in model</span>}
            </div>
            {c.chart === 'none'
              ? <p style={{ fontSize: 12, color: COLORS.slate, margin: 0, lineHeight: 1.5 }}>{NOTE[c.role] || 'No chart.'}<br /><span style={{ color: '#94A3B8' }}>{c.reason}</span></p>
              : <ColumnChart chart={c} baseRate={d.base_rate} />}
            {c.warnings.includes('suspected_leakage') && <div style={{ marginTop: 8, fontSize: 11, color: '#B45309', display: 'flex', gap: 5 }}><AlertTriangle size={12} style={{ flexShrink: 0, marginTop: 1 }} />This column alone almost decides the target. A second model without it is trained for comparison.</div>}
          </Card>))}
      </div>
      {shown.length === 0 && <p style={{ fontSize: 13, color: COLORS.slate }}>No columns match.</p>}
    </div>
  );
}
