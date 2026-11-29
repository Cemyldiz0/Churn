import { Users, AlertTriangle, Activity, Wallet } from 'lucide-react';
import { api, useApi } from '../api';
import { useModel } from '../ModelContext';
import { Card, ErrorBox, KPICard, Loading, PageHeader } from '../components/ui';
import { DonutChart, TrendChart } from '../components/charts';
import InsightCard from '../components/InsightCard';
import { COLORS, h3, num, pct } from '../theme';

export default function DashboardPage() {
  const { settings, modules, riskBands, segmentColor } = useModel();
  const model = settings?.active_model;
  const { data, error, loading } = useApi(() => api.dashboard(model), [model]);
  if (error) return <ErrorBox error={error} />;
  if (loading || !data) return <Loading text="Scoring customer base…" />;
  const k = data.kpis;
  const risk = [{ label: 'High', value: k.high_risk, color: COLORS.high }, { label: 'Medium', value: k.medium_risk, color: COLORS.medium }, { label: 'Low', value: k.low_risk, color: COLORS.low }];

  return (
    <div>
      <PageHeader title="Overview" subtitle={`${data.dataset} · scored with ${data.model_label}`} />
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4,1fr)', gap: 16, marginBottom: 24 }}>
        <KPICard icon={Users} label="Total customers" value={num(k.total_customers)} sub="Reference dataset" color="blue" />
        <KPICard icon={AlertTriangle} label="High risk" value={num(k.high_risk)} sub={`${pct(k.high_risk / k.total_customers, 0)} of base · p ≥ ${riskBands.high.toFixed(2)}`} color="red" />
        <KPICard icon={Activity} label="Avg. churn probability" value={pct(k.avg_churn_prob)} sub={`Actual churn rate ${pct(k.actual_churn_rate)}`} color="amber" />
        {k.value_column
          ? <KPICard icon={Wallet} label={k.value_estimated ? 'Value at risk (estimated)' : 'Value at risk'} value={num(k.value_at_risk)} sub={`${pct(k.value_at_risk / Math.max(1, k.value_total), 0)} of total ${k.value_label} (high risk)`} color="purple" />
          : <KPICard icon={Wallet} label="Flagged at threshold" value={num(k.flagged_at_threshold)} sub="current decision threshold" color="purple" />}
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: modules.trend ? '2fr 1fr' : '1fr', gap: 20, marginBottom: 24 }}>
        {modules.trend && <Card>
          <h3 style={h3}>Churn by signup month – actual vs predicted</h3>
          {data.monthly_trend.length
            ? <TrendChart data={data.monthly_trend} xKey="month" yDomain={[0.3, 0.7]} yFormat={v => pct(v, 0)}
                series={[{ key: 'actual', label: 'Actual churn rate', color: COLORS.blue, type: 'area' }, { key: 'predicted', label: 'Mean predicted probability', color: COLORS.high, type: 'line', dashed: true }]} />
            : <p style={{ fontSize: 12, color: COLORS.slate }}>No dated rows to plot.</p>}
        </Card>}
        <Card>
          <h3 style={h3}>Risk distribution</h3>
          <DonutChart data={risk} centerLabel="customers" height={190} />
        </Card>
      </div>

      {data.segments.length > 0 && (
        <div style={{ display: 'grid', gridTemplateColumns: `repeat(${Math.min(6, data.segments.length)},1fr)`, gap: 14, marginBottom: 24 }}>
          {[...data.segments].sort((a, b) => (b.avg_value ?? 0) - (a.avg_value ?? 0)).map(s => {
            const c = segmentColor(s.segment);
            return (
              <Card key={s.segment} style={{ padding: 18, borderTop: `3px solid ${c}` }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 10 }}>
                  <span style={{ fontSize: 13, fontWeight: 700, color: COLORS.ink }}>{s.segment}</span><span style={{ fontSize: 11, color: COLORS.slate }}>{num(s.customers)}</span>
                </div>
                <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                  <div><p style={{ fontSize: 11, color: '#9AA19A', margin: 0 }}>Churn</p><p style={{ fontSize: 16, fontWeight: 700, color: c, margin: '2px 0 0' }}>{pct(s.churn_rate, 0)}</p></div>
                  {s.avg_value != null && <div><p style={{ fontSize: 11, color: '#9AA19A', margin: 0 }}>Avg value</p><p style={{ fontSize: 16, fontWeight: 700, color: '#3A423D', margin: '2px 0 0' }}>{num(s.avg_value)}</p></div>}
                </div>
                <div style={{ height: 4, background: '#F0EEE7', borderRadius: 2, marginTop: 10, overflow: 'hidden' }}><div style={{ width: `${s.churn_rate * 100}%`, height: '100%', background: c }} /></div>
              </Card>
            );
          })}
        </div>
      )}

      <div style={{ marginBottom: 24 }}><InsightCard scope="executive" model={model} title="Executive briefing (AI-assisted interpretation)" /></div>

      {data.by_type.length > 0 && (
        <Card>
          <h3 style={h3}>By customer type</h3>
          <div style={{ display: 'flex', gap: 40 }}>
            {data.by_type.map(t => <div key={t.type}><div style={{ fontSize: 13, fontWeight: 700, color: COLORS.ink }}>{t.type}</div>
              <div style={{ fontSize: 12, color: COLORS.slate }}>{num(t.customers)} customers · actual churn {pct(t.churn_rate)} · predicted {pct(t.avg_prob)}</div></div>)}
          </div>
        </Card>
      )}
    </div>
  );
}
