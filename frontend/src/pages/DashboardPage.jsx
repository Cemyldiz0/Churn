// Overview: only customers who can still be contacted. History (customers who already left) appears once, as the
// track record at the bottom, where it is evidence rather than a to-do list.
import { AlertTriangle, ArrowRight, ShieldCheck, TrendingDown, Users, Wallet } from 'lucide-react';
import { api, useApi } from '../api';
import { useModel } from '../ModelContext';
import { Card, ErrorBox, KPICard, Loading, PageHeader, PopulationBar, RiskBadge } from '../components/ui';
import { DonutChart } from '../components/charts';
import InsightCard from '../components/InsightCard';
import { COLORS, btnGhost, h3, num, pct, riskColor, td, th } from '../theme';

const RiskMeter = ({ value, color }) => (
  <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
    <div style={{ width: 90, height: 6, background: '#EFEDE6', borderRadius: 3, overflow: 'hidden' }}><div style={{ width: `${Math.min(100, value * 100)}%`, height: '100%', background: color, borderRadius: 3 }} /></div>
    <span style={{ fontWeight: 600, color: COLORS.ink, minWidth: 40 }}>{pct(value, 0)}</span>
  </div>
);

export default function DashboardPage({ goTo }) {
  const { settings, riskBands, segmentColor, popKey } = useModel();
  const model = settings?.active_model;
  const { data, error, loading } = useApi(() => api.dashboard(model), [model, popKey]);
  if (error) return <ErrorBox error={error} />;
  if (loading || !data) return <Loading text="Scoring current customers…" />;
  const k = data.kpis, t = data.track_record, total = Math.max(1, k.total_customers);
  const risk = [{ label: 'High', value: k.high_risk, color: COLORS.high }, { label: 'Medium', value: k.medium_risk, color: COLORS.medium }, { label: 'Low', value: k.low_risk, color: COLORS.low }];
  const hasValue = !!k.value_column;

  return (
    <div>
      <PageHeader title="Overview" subtitle={`${data.dataset} · scored with ${data.model_label}`} />
      <PopulationBar goTo={goTo} />

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4,1fr)', gap: 16, marginBottom: 20 }}>
        <KPICard icon={Users} label="Current customers" value={num(k.total_customers)} sub="Still with you, so still reachable" color="blue" />
        <KPICard icon={AlertTriangle} label="High risk" value={num(k.high_risk)} sub={`${pct(k.high_risk / total, 1)} of current customers · probability ≥ ${riskBands.high.toFixed(2)}`} color="red" />
        {hasValue
          ? <KPICard icon={Wallet} label={k.value_estimated ? 'Value at risk (estimated)' : 'Value at risk'} value={num(k.value_at_risk)} sub={`${pct(k.value_at_risk / Math.max(1, k.value_total), 0)} of total ${k.value_label}, held by high-risk customers`} color="purple" />
          : <KPICard icon={Wallet} label="Above alert threshold" value={num(k.flagged_at_threshold)} sub={`probability ≥ ${settings?.threshold?.toFixed(2)}`} color="purple" />}
        <KPICard icon={TrendingDown} label="Expected to leave if nothing is done" value={num(k.expected_churners)} sub={`Average risk ${pct(k.avg_churn_prob)}${hasValue ? ` · ${num(k.expected_value_loss)} ${k.value_label} expected loss` : ''}`} color="amber" />
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: data.segments.length ? '1fr 2fr' : '1fr', gap: 20, marginBottom: 20 }}>
        <Card>
          <h3 style={h3}>Risk distribution</h3>
          <DonutChart data={risk} centerLabel="customers" height={200} />
        </Card>
        {data.segments.length > 0 && (
          <Card style={{ padding: 0, overflow: 'hidden' }}>
            <div style={{ padding: '20px 24px 14px' }}><h3 style={{ ...h3, margin: 0 }}>Where the risk sits</h3></div>
            <table style={{ width: '100%', borderCollapse: 'collapse' }}>
              <thead><tr>{['Segment', 'Customers', 'Average risk now', 'High risk', hasValue ? `Avg ${k.value_label}` : null, 'Left in the past'].filter(Boolean).map(h => <th key={h} style={th}>{h}</th>)}</tr></thead>
              <tbody>{data.segments.map(s => (
                <tr key={s.segment} style={{ borderTop: `1px solid ${COLORS.border}` }}>
                  <td style={{ ...td, fontWeight: 600, color: COLORS.ink }}><span style={{ display: 'inline-block', width: 8, height: 8, borderRadius: 4, background: segmentColor(s.segment), marginRight: 8 }} />{s.segment}</td>
                  <td style={td}>{num(s.customers)}</td>
                  <td style={td}><RiskMeter value={s.avg_prob} color={segmentColor(s.segment, COLORS.blue)} /></td>
                  <td style={{ ...td, fontWeight: 600, color: s.high_risk ? COLORS.high : COLORS.slate }}>{num(s.high_risk)}</td>
                  {hasValue && <td style={td}>{s.avg_value == null ? '–' : num(s.avg_value)}</td>}
                  <td style={{ ...td, color: COLORS.slate }}>{s.past_churn_rate == null ? '–' : pct(s.past_churn_rate, 0)}</td>
                </tr>))}</tbody>
            </table>
          </Card>
        )}
      </div>

      {data.top_risk.length > 0 && (
        <Card style={{ padding: 0, overflow: 'hidden', marginBottom: 20 }}>
          <div style={{ padding: '18px 24px', display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 12 }}>
            <div><h3 style={{ ...h3, margin: 0 }}>Contact first</h3><p style={{ fontSize: 12.5, color: COLORS.slate, margin: '4px 0 0' }}>High-risk customers ranked by {hasValue ? `expected loss (risk × ${k.value_label})` : 'churn probability'}, with the main reason and the suggested action.</p></div>
            <button style={btnGhost} onClick={() => goTo('retention')}>Full retention plan<ArrowRight size={13} /></button>
          </div>
          <div style={{ overflowX: 'auto' }}><table style={{ width: '100%', borderCollapse: 'collapse' }}>
            <thead><tr>{['Customer', 'Risk', '', data.segments.length ? 'Segment' : null, hasValue ? k.value_label : null, 'Main reason', 'Suggested action'].filter(h => h !== null).map((h, i) => <th key={i} style={th}>{h}</th>)}</tr></thead>
            <tbody>{data.top_risk.map((r, i) => (
              <tr key={i} style={{ borderTop: `1px solid ${COLORS.border}` }}>
                <td style={{ ...td, whiteSpace: 'nowrap' }}><button className="linklike" title="Open this customer" onClick={() => goTo('single', r.id)}>{r.id}</button></td>
                <td style={{ ...td, fontWeight: 700, color: riskColor(r.risk_level) }}>{pct(r.churn_prob, 0)}</td>
                <td style={td}><RiskBadge risk={r.risk_level} /></td>
                {data.segments.length > 0 && <td style={td}>{r.segment ?? '–'}</td>}
                {hasValue && <td style={td}>{r.value == null ? '–' : num(r.value, 1)}</td>}
                <td style={td}>{r.reason ? <>{r.reason.display} <span style={{ color: COLORS.high, fontWeight: 600 }}>+{(r.reason.points * 100).toFixed(0)} pts</span></> : '–'}</td>
                <td style={{ ...td, color: COLORS.ink }}>{r.action}</td>
              </tr>))}</tbody>
          </table></div>
        </Card>
      )}

      <div style={{ marginBottom: 20 }}><InsightCard scope="executive" model={model} title="Executive briefing (AI-assisted interpretation)" /></div>

      {data.by_type.length > 0 && (
        <Card style={{ marginBottom: 20 }}>
          <h3 style={h3}>By customer type</h3>
          <div style={{ display: 'flex', gap: 48, flexWrap: 'wrap' }}>
            {data.by_type.map(x => <div key={x.type}><div style={{ fontSize: 13, fontWeight: 650, color: COLORS.ink }}>{x.type}</div>
              <div style={{ fontSize: 12.5, color: COLORS.slate, marginTop: 2 }}>{num(x.customers)} customers · average risk {pct(x.avg_prob)} · {num(x.high_risk)} high risk</div></div>)}
          </div>
        </Card>
      )}

      {t && (
        <div style={{ display: 'flex', alignItems: 'center', gap: 14, padding: '14px 20px', borderRadius: 10, border: '1px solid #CFE3D7', background: '#F3F9F5' }}>
          <ShieldCheck size={20} color={COLORS.low} style={{ flexShrink: 0 }} />
          <div style={{ flex: 1, fontSize: 13, color: '#3A423D', lineHeight: 1.55 }}>
            <strong style={{ color: COLORS.ink }}>Track record.</strong> On {num(t.n_test)} past customers the model had never seen, <strong>{num(t.hits)} of the {num(t.top_n)}</strong> it ranked riskiest really left ({pct(t.precision_at_top20, 1)}).
            {t.recall_at_top20 != null && <> Those {num(t.top_n)} were {pct(t.recall_at_top20, 0)} of everyone who left.</>}
          </div>
          <button style={btnGhost} onClick={() => goTo('performance')}>How we measured this<ArrowRight size={13} /></button>
        </div>
      )}
    </div>
  );
}
