import { useEffect, useMemo, useState } from 'react';
import { RefreshCw } from 'lucide-react';
import { api, useApi } from '../api';
import { useModel } from '../ModelContext';
import { Card, ErrorBox, Loading, PageHeader, PopulationBar, PriorityBadge, RiskBadge } from '../components/ui';
import { COLORS, h3, input, label, num, pct, riskColor, riskLevel, td, th } from '../theme';

export default function RetentionPage({ goTo }) {
  const { settings, models, riskBands, segmentColor, popKey } = useModel();
  const model = settings?.active_model;
  const { data, error, loading } = useApi(() => api.retention(model), [model, popKey]);
  const schema = useApi(() => api.inputSchema(), []);
  const [ov, setOv] = useState({});
  const [sim, setSim] = useState(null);
  const [simModel, setSimModel] = useState('');
  // Simülatör alanları: sayısal/ordinal ve bir rolü olan ilk 6 alan (jenerik)
  const simFields = useMemo(() => (schema.data?.fields || []).filter(f => f.role && (f.kind === 'numeric' || f.kind === 'ordinal') && !f.derived).slice(0, 6), [schema.data]);
  const base = useMemo(() => Object.fromEntries((schema.data?.fields || []).map(f => [f.name, f.default])), [schema.data]);
  useEffect(() => {
    if (!schema.data) return;
    const t = setTimeout(() => { api.whatif(base, ov, simModel || undefined).then(setSim).catch(() => {}); }, 250);
    return () => clearTimeout(t);
  }, [ov, base, simModel, schema.data]);

  if (error) return <ErrorBox error={error} />;
  if (loading || !data) return <Loading />;
  const rows = data.matrix.filter(r => r.customers > 0);
  const totCost = rows.reduce((s, r) => s + r.total_cost, 0), totSaved = rows.reduce((s, r) => s + r.expected_customers_saved, 0);

  return (
    <div>
      <PageHeader title="Retention plan" subtitle={`${data.segment_column ? 'Segment × risk' : 'Risk-level'} action matrix (ranked by value saved) and a live what-if simulator on the real model`} />
      <PopulationBar goTo={goTo} />
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4,1fr)', gap: 12, marginBottom: 16 }}>
        {[['Action cells', rows.length], ['Customers covered', num(rows.reduce((s, r) => s + r.customers, 0))], ['Expected customers saved', num(totSaved)], ['Total campaign cost', '$' + num(totCost)]].map(([l, v]) => (
          <Card key={l} style={{ padding: '14px 18px' }}><div style={{ fontSize: 11, color: COLORS.slate, fontWeight: 600, textTransform: 'uppercase' }}>{l}</div><div style={{ fontSize: 22, fontWeight: 700, color: COLORS.ink }}>{v}</div></Card>))}
      </div>
      <Card style={{ padding: 0, overflow: 'hidden', marginBottom: 20 }}>
        <div style={{ overflowX: 'auto' }}><table style={{ width: '100%', borderCollapse: 'collapse' }}>
          <thead><tr style={{ background: '#F8F7F2' }}>{['Segment', 'Risk', 'Customers', 'Avg prob', data.value_column ? `Avg ${data.value_label}` : null, 'Action', 'Unit cost', 'Uplift', 'Saved (exp.)', 'Value saved', 'Priority'].filter(Boolean).map(h => <th key={h} style={th}>{h}</th>)}</tr></thead>
          <tbody>{rows.map((r, i) => (
            <tr key={i} style={{ borderBottom: '1px solid #F0EEE7' }}>
              <td style={{ ...td, fontWeight: 700, color: segmentColor(r.segment, COLORS.ink) }}>{r.segment}</td><td style={td}><RiskBadge risk={r.risk_level} /></td>
              <td style={td}>{num(r.customers)}</td><td style={{ ...td, color: riskColor(r.risk_level), fontWeight: 600 }}>{pct(r.avg_prob)}</td>
              {data.value_column && <td style={td}>{num(r.avg_value)}</td>}
              <td style={{ ...td, color: COLORS.ink }}>{r.action}</td><td style={td}>${r.unit_cost}</td><td style={td}>{pct(r.expected_retention_uplift, 0)}</td>
              <td style={td}>{num(r.expected_customers_saved)}</td><td style={{ ...td, fontWeight: 700, color: COLORS.blue }}>{num(r.value_saved)}</td><td style={td}><PriorityBadge p={r.priority} /></td>
            </tr>))}</tbody></table></div>
        <div style={{ padding: '10px 16px', background: '#FBF6E6', borderTop: '1px solid #EBD79A', fontSize: 12, color: '#74490B' }}>
          {data.assumption_note}
          {data.value_estimated && ' Customer value is estimated from spending, because this dataset has no customer-value column.'}
          {!data.value_column && ' This dataset has no customer-value column, so “value saved” is the expected number of customers kept.'}
        </div>
      </Card>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 20 }}>
        <Card>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 16 }}>
            <h3 style={{ ...h3, margin: 0, display: 'flex', alignItems: 'center', gap: 8 }}><RefreshCw size={16} color={COLORS.blue} />What-if simulator</h3>
            <select value={simModel} onChange={e => setSimModel(e.target.value)} style={{ ...input, width: 200 }}><option value="">Active model</option>{models.map(m => <option key={m.key} value={m.key}>{m.label}</option>)}</select>
          </div>
          <p style={{ fontSize: 12, color: COLORS.slate, margin: '0 0 14px' }}>Base case = training medians. Move a slider; the real model is re-scored.</p>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 14 }}>
            {simFields.map(f => { const v = ov[f.name] ?? f.default; return (
              <div key={f.name}><label style={label}>{f.display}: <strong>{Number(v).toFixed(f.kind === 'ordinal' ? 0 : 1)}</strong></label>
                <input type="range" min={f.min} max={f.max} step={f.step} value={v} onChange={e => setOv(o => ({ ...o, [f.name]: +e.target.value }))} style={{ width: '100%' }} /></div>); })}
          </div>
          <button onClick={() => setOv({})} style={{ marginTop: 12, fontSize: 12, color: COLORS.blue, background: 'none', border: 'none', cursor: 'pointer' }}>Reset to base case</button>
        </Card>
        <Card style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', background: '#F8F7F2' }}>
          {sim ? (<>
            <div style={{ display: 'flex', gap: 40, alignItems: 'baseline' }}>
              <div style={{ textAlign: 'center' }}><div style={{ fontSize: 12, color: COLORS.slate }}>Base</div><div style={{ fontSize: 32, fontWeight: 650, letterSpacing: -0.8, color: '#9AA19A' }}>{pct(sim.base_prob)}</div></div>
              <div style={{ fontSize: 24, color: COLORS.slate }}>→</div>
              <div style={{ textAlign: 'center' }}><div style={{ fontSize: 12, color: COLORS.slate }}>Scenario</div><div style={{ fontSize: 46, fontWeight: 700, letterSpacing: -1.2, color: riskColor(riskLevel(sim.new_prob, riskBands)) }}>{pct(sim.new_prob)}</div></div>
            </div>
            <div style={{ fontSize: 14, fontWeight: 600, color: sim.delta < 0 ? COLORS.low : COLORS.high, marginTop: 8 }}>{sim.delta > 0 ? '+' : ''}{(sim.delta * 100).toFixed(1)} points</div>
            <div style={{ fontSize: 11, color: COLORS.slate, marginTop: 6 }}>model: {sim.model}</div>
          </>) : <Loading text="Simulating…" />}
        </Card>
      </div>
    </div>
  );
}
