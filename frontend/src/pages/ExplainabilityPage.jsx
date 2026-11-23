import { useState } from 'react';
import { api, useApi } from '../api';
import { useModel } from '../ModelContext';
import { Card, ErrorBox, Legend, Loading, PageHeader, ShapBars, Tabs } from '../components/ui';
import { HBarChart, VBarChart } from '../components/charts';
import InsightCard from '../components/InsightCard';
import { COLORS, SEGMENT_COLORS, h3, input } from '../theme';

export default function ExplainabilityPage() {
  const { settings, models } = useModel();
  const [model, setModel] = useState('');
  const key = model || settings?.active_model;
  const { data, error, loading } = useApi(() => api.explainGlobal(key), [key]);
  const [by, setBy] = useState(null);
  const [seg, setSeg] = useState(null);
  if (error) return <ErrorBox error={error} />;
  if (loading || !data) return <Loading />;

  const byOptions = Object.keys(data.segment_importance || {});
  const curBy = by && byOptions.includes(by) ? by : byOptions[0];
  const segs = Object.keys(data.segment_importance?.[curBy] || {});
  const cur = seg && segs.includes(seg) ? seg : segs[0];
  const segData = (data.segment_importance?.[curBy]?.[cur] || []).slice(0, 6);
  const globalItems = data.global_importance.slice(0, 12).map(d => ({ ...d, shap: d.direction === 'increases_churn' ? d.mean_abs_shap : -d.mean_abs_shap }));
  const interactions = data.interactions.filter(i => i.feature_a);
  const isValueSegment = curBy === byOptions[0];

  return (
    <div>
      <PageHeader title="Explainability" subtitle={`SHAP on ${data.n_explained} held-out customers · ${data.label} (${data.algorithm})`}
        right={<select value={model} onChange={e => setModel(e.target.value)} style={{ ...input, width: 240 }}>
          <option value="">Active model ({settings?.active_model})</option>{models.map(m => <option key={m.key} value={m.key}>{m.label}</option>)}</select>} />
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 20, marginBottom: 20 }}>
        <Card><h3 style={h3}>Global feature importance (mean |SHAP|)</h3><ShapBars items={globalItems} /><Legend /></Card>
        <Card>
          <h3 style={h3}>Interaction effects {interactions[0]?.source && <span style={{ fontSize: 11, color: COLORS.slate, fontWeight: 400 }}>· {interactions[0].source}</span>}</h3>
          {interactions.length ? <HBarChart data={interactions.map(i => ({ label: i.display, value: i.mean_abs_interaction, color: COLORS.purple }))} labelWidth={200} valueFormat={v => v.toFixed(4)} />
            : <p style={{ fontSize: 12, color: COLORS.slate }}>{data.interactions[0]?.note || 'n/a'}</p>}
        </Card>
      </div>
      {byOptions.length > 0 && (
        <Card style={{ marginBottom: 20 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 14, flexWrap: 'wrap', gap: 10 }}>
            <h3 style={{ ...h3, margin: 0 }}>Segment-level churn drivers</h3><Tabs options={byOptions} value={curBy} onChange={v => { setBy(v); setSeg(null); }} />
          </div>
          <div style={{ marginBottom: 14 }}><Tabs options={segs} value={cur} onChange={setSeg} colorOf={s => SEGMENT_COLORS[s] || COLORS.blue} /></div>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 24 }}>
            <VBarChart data={segData.map(d => ({ label: d.display, value: d.mean_abs_shap, color: d.mean_shap > 0 ? COLORS.high : COLORS.blue }))} />
            <div style={{ padding: 16, background: '#F8FAFC', borderRadius: 8, fontSize: 12, color: '#475569', lineHeight: 1.8 }}>
              <strong>{curBy}: {cur}</strong><p style={{ margin: '6px 0' }}>Top drivers in this segment (red pushes churn up, blue pulls it down):</p>
              {segData.map(d => <div key={d.feature}>• {d.display} <span style={{ color: d.mean_shap > 0 ? COLORS.high : COLORS.blue }}>({d.mean_shap > 0 ? '+' : ''}{(d.mean_shap * 100).toFixed(1)}%)</span></div>)}
            </div>
          </div>
        </Card>
      )}
      {isValueSegment && cur && <div style={{ marginBottom: 20 }}><InsightCard scope="segment" model={key} payload={{ segment: cur }} title={`Segment briefing: ${cur}`} compact /></div>}
      <Card>
        <h3 style={h3}>LIME – local explanation of the highest-risk held-out customer (p = {(data.lime_example.churn_prob * 100).toFixed(1)}%)</h3>
        <ShapBars items={data.lime_example.weights.map(w => ({ display: w.rule, shap: w.weight }))} />
        <p style={{ fontSize: 11, color: COLORS.slate, marginTop: 10 }}>LIME fits a local linear model around one customer; weights are in log-odds units.</p>
      </Card>
    </div>
  );
}
