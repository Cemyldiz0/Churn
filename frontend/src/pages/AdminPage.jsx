import { useEffect, useState } from 'react';
import { Calculator, CheckCircle, Layers, Target, User, Users } from 'lucide-react';
import { api } from '../api';
import { useModel } from '../ModelContext';
import { Card, ErrorBox, Loading, PageHeader } from '../components/ui';
import { LineChart } from '../components/charts';
import { COLORS, btnPrimary, h3, input, label, num, pct } from '../theme';

const ROLES = [
  { name: 'Customer representative', access: ['Dashboard', 'Single prediction'], color: COLORS.blue },
  { name: 'Business manager', access: ['Dashboard', 'Batch prediction', 'Segmentation', 'Retention'], color: COLORS.purple },
  { name: 'Data scientist', access: ['All pages incl. Model performance & Admin'], color: COLORS.low },
];

function ThresholdOptimizer({ update }) {
  const [fp, setFp] = useState(20); const [fn, setFn] = useState(150);
  const [res, setRes] = useState(null); const [busy, setBusy] = useState(false); const [error, setError] = useState(null);
  const run = async () => { setBusy(true); setError(null); try { setRes(await api.optimizeThreshold(fp, fn)); } catch (e) { setError(e.message); } finally { setBusy(false); } };
  return (
    <Card>
      <h3 style={{ ...h3, display: 'flex', alignItems: 'center', gap: 8 }}><Calculator size={16} color={COLORS.medium} />Cost-based threshold optimisation</h3>
      <p style={{ fontSize: 12, color: COLORS.slate, margin: '0 0 14px' }}>Total cost = FP × campaign cost + FN × lost-customer cost, scanned over every threshold on the locked test set.</p>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr auto', gap: 12, alignItems: 'end' }}>
        <div><label style={label}>False positive cost (unneeded campaign, $)</label><input type="number" value={fp} min={0} onChange={e => setFp(+e.target.value)} style={input} /></div>
        <div><label style={label}>False negative cost (lost customer, $)</label><input type="number" value={fn} min={0} onChange={e => setFn(+e.target.value)} style={input} /></div>
        <button onClick={run} disabled={busy} style={btnPrimary}>{busy ? 'Scanning…' : 'Optimise'}</button>
      </div>
      {error && <div style={{ marginTop: 12 }}><ErrorBox error={error} /></div>}
      {res && (<div style={{ marginTop: 16 }}>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4,1fr)', gap: 10, marginBottom: 12 }}>
          {[['Optimal threshold', res.best.threshold.toFixed(2), COLORS.blue], ['Total cost at optimum', '$' + num(res.best.cost), COLORS.ink], [`Cost at current (${res.current.threshold.toFixed(2)})`, '$' + num(res.current.cost), COLORS.slate], ['Savings on test set', '$' + num(res.savings_vs_current), res.savings_vs_current > 0 ? COLORS.low : COLORS.slate]].map(([l, v, c]) => (
            <div key={l} style={{ padding: 12, background: '#F8FAFC', borderRadius: 8 }}><div style={{ fontSize: 11, color: COLORS.slate }}>{l}</div><div style={{ fontSize: 18, fontWeight: 700, color: c }}>{v}</div></div>))}
        </div>
        <LineChart data={res.curve} xKey="threshold" height={180} showLegend={false} marginLeft={72} xFormat={v => v.toFixed(2)} yFormat={v => '$' + num(v)} refX={res.best.threshold} refXLabel="optimum"
          series={[{ key: 'cost', label: 'Total cost', color: COLORS.high }]} />
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: 8 }}>
          <span style={{ fontSize: 12, color: COLORS.slate }}>At {res.best.threshold.toFixed(2)}: {res.best.flagged} of {res.n} test customers flagged · precision {pct(res.best.precision, 0)} · recall {pct(res.best.recall, 0)} · model {res.model}</span>
          <button onClick={() => update({ threshold: res.best.threshold })} style={{ ...btnPrimary, background: COLORS.low }}>Apply {res.best.threshold.toFixed(2)}</button>
        </div>
      </div>)}
    </Card>
  );
}

export default function AdminPage() {
  const { settings, models, update, error } = useModel();
  const [thr, setThr] = useState(0.5); const [saving, setSaving] = useState(false);
  useEffect(() => { if (settings) setThr(settings.threshold); }, [settings]);
  if (error) return <ErrorBox error={error} />;
  if (!settings) return <Loading />;
  const save = async (body) => { setSaving(true); try { await update(body); } finally { setSaving(false); } };
  return (
    <div>
      <PageHeader title="Admin & settings" subtitle="Decision threshold, active model, cost-based optimisation, role model (conceptual)" />
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 20, marginBottom: 20 }}>
        <Card>
          <h3 style={{ ...h3, display: 'flex', alignItems: 'center', gap: 8 }}><Target size={16} color={COLORS.blue} />Decision threshold</h3>
          <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 8 }}><span style={{ fontSize: 13, color: '#475569' }}>A customer is flagged when p ≥ threshold</span><span style={{ fontSize: 16, fontWeight: 700, color: COLORS.blue }}>{thr.toFixed(2)}</span></div>
          <input type="range" min={0.1} max={0.9} step={0.05} value={thr} onChange={e => setThr(+e.target.value)} onMouseUp={() => save({ threshold: thr })} onTouchEnd={() => save({ threshold: thr })} style={{ width: '100%' }} />
          <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 11, color: '#94A3B8', marginTop: 4 }}><span>High recall (0.1)</span><span>Balanced (0.5)</span><span>High precision (0.9)</span></div>
          <div style={{ padding: 14, background: '#F8FAFC', borderRadius: 8, fontSize: 12, color: '#475569', lineHeight: 1.8, marginTop: 14 }}>
            Saved threshold <strong>{settings.threshold.toFixed(2)}</strong> → <strong>{num(settings.flagged_at_threshold)}</strong> of {num(settings.total_customers)} customers flagged ({pct(settings.flagged_at_threshold / settings.total_customers, 0)}). {saving && '· saving…'}
          </div>
        </Card>
        <Card>
          <h3 style={{ ...h3, display: 'flex', alignItems: 'center', gap: 8 }}><Layers size={16} color={COLORS.purple} />Active model</h3>
          {models.map(m => (
            <div key={m.key} onClick={() => !m.active && save({ active_model: m.key })} style={{ padding: '12px 16px', borderRadius: 8, border: m.active ? `2px solid ${COLORS.blue}` : `1px solid ${COLORS.border}`, background: m.active ? '#EFF6FF' : '#fff', marginBottom: 8, cursor: 'pointer', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <div><div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>{m.active && <CheckCircle size={16} color={COLORS.blue} />}<span style={{ fontSize: 13, fontWeight: m.active ? 700 : 500, color: COLORS.ink }}>{m.label}</span></div>
                <div style={{ fontSize: 11, color: COLORS.slate, marginTop: 2 }}>{m.experiment} · {m.algorithm} · {m.n_features} features · trained {m.trained_at?.slice(0, 16).replace('T', ' ')}</div></div>
              {m.test && <span style={{ fontSize: 12, color: COLORS.slate }}>AUC {m.test.roc_auc.toFixed(4)} · F1 {m.test.f1.toFixed(3)}</span>}
            </div>))}
          <p style={{ fontSize: 11, color: COLORS.slate, margin: '8px 0 0' }}>Production uses every core column; Behavioral excludes the spending column and relies on usage / RFM / service signals.</p>
        </Card>
      </div>
      <div style={{ marginBottom: 20 }}><ThresholdOptimizer update={save} /></div>
      <Card>
        <h3 style={{ ...h3, display: 'flex', alignItems: 'center', gap: 8 }}><Users size={16} color={COLORS.low} />User roles (conceptual – no authentication in this prototype)</h3>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3,1fr)', gap: 16 }}>
          {ROLES.map(r => (<div key={r.name} style={{ padding: 20, borderRadius: 10, border: `1px solid ${r.color}30`, background: `${r.color}08` }}>
            <div style={{ width: 40, height: 40, borderRadius: 10, background: `${r.color}20`, display: 'flex', alignItems: 'center', justifyContent: 'center', marginBottom: 12 }}><User size={20} color={r.color} /></div>
            <h4 style={{ fontSize: 14, fontWeight: 600, color: COLORS.ink, margin: '0 0 8px' }}>{r.name}</h4>
            {r.access.map(a => <div key={a} style={{ fontSize: 12, color: COLORS.slate, display: 'flex', alignItems: 'center', gap: 4, marginBottom: 2 }}><CheckCircle size={10} color={r.color} />{a}</div>)}
          </div>))}
        </div>
      </Card>
    </div>
  );
}
