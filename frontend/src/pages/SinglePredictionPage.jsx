import { useEffect, useMemo, useState } from 'react';
import { Brain, FileText, Search, Target, Zap } from 'lucide-react';
import { api, useApi } from '../api';
import { useModel } from '../ModelContext';
import { Card, ChurnGauge, ErrorBox, Legend, Loading, PageHeader, PriorityBadge, RiskBadge, ShapBars } from '../components/ui';
import DynamicForm from '../components/DynamicForm';
import InsightCard from '../components/InsightCard';
import { COLORS, btnGhost, btnPrimary, h3, input } from '../theme';

export default function SinglePredictionPage({ customerId }) {
  const { settings, models, job } = useModel();
  const schema = useApi(() => api.inputSchema(), []);
  const [values, setValues] = useState({});
  const [model, setModel] = useState('');
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const [lookupId, setLookupId] = useState(customerId || '');
  const [loaded, setLoaded] = useState(null);        // { id, source } of the customer the form was filled from

  const load = async (id) => {
    if (!String(id).trim()) return;
    setBusy(true); setError(null);
    try {
      const r = await api.customer(String(id).trim(), job?.job_id, model || undefined);
      setValues(r.customer); setResult(r.prediction); setLoaded({ id: r.id, source: r.source });
    } catch (e) { setError(e.message); setLoaded(null); } finally { setBusy(false); }
  };
  useEffect(() => { if (customerId) load(customerId); /* opened from a list */ // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [customerId]);
  const fields = schema.data?.fields || [];
  const customer = useMemo(() => Object.fromEntries(fields.map(f => [f.name, values[f.name] ?? f.default])), [fields, values]);

  const predict = async () => {
    setBusy(true); setError(null);
    try { setResult(await api.predict(customer, model || undefined)); } catch (e) { setError(e.message); } finally { setBusy(false); }
  };

  if (schema.error) return <ErrorBox error={schema.error} />;
  if (schema.loading) return <Loading text="Loading input schema…" />;

  return (
    <div>
      <PageHeader title="Score a customer" subtitle={`Form generated from the ${schema.data.dataset} schema (${fields.length} inputs); missing values fall back to training medians`}
        right={<select value={model} onChange={e => setModel(e.target.value)} style={{ ...input, width: 240 }}>
          <option value="">Active model ({settings?.active_model})</option>
          {models.map(m => <option key={m.key} value={m.key}>{m.label}</option>)}
        </select>} />
      <div style={{ display: 'grid', gridTemplateColumns: '1.3fr 1fr', gap: 24 }}>
        <Card>
          <h3 style={{ ...h3, display: 'flex', alignItems: 'center', gap: 8 }}><FileText size={16} color={COLORS.blue} />Customer information</h3>
          <form onSubmit={e => { e.preventDefault(); load(lookupId); }} style={{ display: 'flex', gap: 8, alignItems: 'center', margin: '0 0 6px' }}>
            <input value={lookupId} onChange={e => setLookupId(e.target.value)} placeholder="Customer ID" aria-label="Customer ID" style={{ ...input, flex: 1 }} />
            <button type="submit" disabled={busy || !lookupId} style={btnGhost}><Search size={14} />Load customer</button>
          </form>
          <p style={{ fontSize: 12, color: COLORS.slate, margin: '0 0 18px' }}>
            {loaded ? <>Showing customer <strong style={{ color: COLORS.ink }}>{loaded.id}</strong> from the {loaded.source}. Change any value below and press Predict to see how the risk moves.</>
              : 'Type a customer ID to fill the form from your scored list or the training data, or enter the values by hand.'}
          </p>
          <DynamicForm fields={fields} values={values} onChange={(k, v) => setValues(s => ({ ...s, [k]: v }))} />
          <button onClick={predict} disabled={busy} style={{ ...btnPrimary, width: '100%', justifyContent: 'center', padding: 12 }}><Zap size={16} />{busy ? 'Scoring…' : 'Predict churn'}</button>
        </Card>
        <div>
          {error && <ErrorBox error={error} />}
          {!result && !error && (
            <div style={{ background: '#F8F7F2', borderRadius: 12, padding: 40, border: '1px dashed #CFD3CB', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', height: '100%', color: '#9AA19A' }}>
              <Brain size={48} strokeWidth={1.5} /><p style={{ marginTop: 12, fontSize: 14 }}>Fill the form and click Predict</p>
            </div>
          )}
          {result && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
              <Card style={{ textAlign: 'center', padding: '22px 24px 18px' }}>
                <ChurnGauge value={result.churn_prob} level={result.risk_level} />
                <div style={{ marginTop: 8, display: 'flex', justifyContent: 'center', gap: 8, alignItems: 'center' }}>
                  <RiskBadge risk={result.risk_level} /><span style={{ fontSize: 11, color: COLORS.slate }}>{result.flagged ? `flagged (≥ ${result.threshold})` : `below threshold ${result.threshold}`} · {result.model_label}</span>
                </div>
              </Card>
              <Card style={{ padding: 20 }}>
                <h4 style={{ fontSize: 13, fontWeight: 600, color: COLORS.ink, margin: '0 0 12px' }}>Why this score? (base {(result.base_value * 100).toFixed(0)}%)</h4>
                <ShapBars items={result.shap_top} /><Legend />
              </Card>
              <div style={{ background: '#FBF6E6', borderRadius: 12, padding: 16, border: '1px solid #EBD79A' }}>
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 8 }}>
                  <span style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 13, fontWeight: 600, color: '#74490B' }}><Target size={16} color="#A8700F" />Recommended action</span>
                  <PriorityBadge p={result.recommendation.priority} />
                </div>
                <p style={{ fontSize: 13, color: '#5F3C0A', margin: 0, lineHeight: 1.5 }}>{result.recommendation.action}</p>
                <p style={{ fontSize: 11, color: '#8C6410', margin: '8px 0 0' }}>{result.segment ? `Segment ${result.segment} · ` : ''}unit cost ${result.recommendation.cost} · expected uplift {(result.recommendation.expected_retention_uplift * 100).toFixed(0)}% (assumption)</p>
              </div>
              <InsightCard key={`${loaded?.id}:${result.churn_prob}`} scope="customer" model={result.model} payload={{ ...result, customer }} title="Explain to the representative" compact />
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
