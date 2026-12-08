import { api, useApi } from '../api';
import { useModel } from '../ModelContext';
import { Card, ErrorBox, Loading, PageHeader, PopulationBar } from '../components/ui';
import { RadarChart, ScatterChart } from '../components/charts';
import { CLUSTER_COLORS } from '../constants';
import { COLORS, h3, num, pct, td, th } from '../theme';

export default function SegmentationPage({ goTo }) {
  const { settings, segmentColor, popKey } = useModel();
  const model = settings?.active_model;
  const { data, error, loading } = useApi(() => api.segments(model), [model, popKey]);
  if (error) return <ErrorBox error={error} />;
  if (loading || !data) return <Loading text="Clustering…" />;
  const labels = data.column_labels || {};
  const short = c => { const raw = c.replace(/^avg_/, ''); return raw === 'prob' ? 'Churn risk' : (labels[raw] || raw.replace(/_/g, ' ')); };
  const clusters = data.clusters || [];
  const metricKeys = clusters.length ? Object.keys(clusters[0]).filter(k => k.startsWith('avg_')).concat('avg_prob').filter((v, i, a) => a.indexOf(v) === i).slice(0, 7) : [];
  const radarSeries = clusters.map(c => ({
    label: c.segment, color: CLUSTER_COLORS[c.segment] || COLORS.slate,
    values: metricKeys.map(k => { const vals = clusters.map(x => x[k]); const lo = Math.min(...vals), hi = Math.max(...vals); return hi === lo ? 50 : ((c[k] - lo) / (hi - lo)) * 100; }),
  }));
  const q = data.quality || {};

  return (
    <div>
      <PageHeader title="Segments" subtitle={`K-Means (k=${data.k}) on ${data.columns?.length} behavioural columns · compared with GMM and DBSCAN`} />
      <PopulationBar goTo={goTo} />
      <div style={{ display: 'grid', gridTemplateColumns: '3fr 2fr', gap: 20, marginBottom: 20 }}>
        <Card>
          <h3 style={h3}>{data.scatter_axes ? `${data.scatter_axes.x} × ${data.scatter_axes.y}` : 'Behavioural clusters'}, coloured by cluster</h3>
          {data.scatter ? <ScatterChart data={data.scatter.map(d => ({ x: d.x, y: d.y, group: d.cluster, prob: d.prob }))} colors={CLUSTER_COLORS}
            xLabel={data.scatter_axes.x} yLabel={data.scatter_axes.y} tooltipFormat={d => <><strong>{d.group}</strong><div>churn p = {pct(d.prob)}</div></>} />
            : <p style={{ fontSize: 12, color: COLORS.slate }}>Scatter needs at least two numeric behaviour columns.</p>}
        </Card>
        <Card><h3 style={h3}>Cluster radar profile (normalised)</h3><RadarChart axes={metricKeys.map(short)} series={radarSeries} /></Card>
      </div>
      <div style={{ display: 'grid', gridTemplateColumns: `repeat(${Math.max(1, clusters.length)},1fr)`, gap: 16, marginBottom: 20 }}>
        {clusters.map(c => { const col = CLUSTER_COLORS[c.segment] || COLORS.slate; return (
          <Card key={c.segment} style={{ padding: 20, borderLeft: `4px solid ${col}` }}>
            <h4 style={{ fontSize: 14, fontWeight: 700, color: COLORS.ink, margin: '0 0 12px' }}>{c.segment}</h4>
            <div style={{ fontSize: 12, color: '#545C56', lineHeight: 2 }}>
              {[['Customers', num(c.customers)], ['Average risk now', pct(c.avg_prob, 0)], ['High risk', num(c.high_risk)], ['Left in the past', c.past_churn_rate == null ? '–' : pct(c.past_churn_rate, 0)], ...metricKeys.filter(k => k !== 'avg_prob').map(k => [short(k), Number(c[k]).toFixed(2)])].map(([l, v]) => (
                <div key={l} style={{ display: 'flex', justifyContent: 'space-between' }}><span>{l}</span><strong style={l === 'Average risk now' ? { color: col } : null}>{v}</strong></div>))}
            </div>
          </Card>); })}
      </div>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 2fr', gap: 20 }}>
        <Card style={{ padding: 0, overflow: 'hidden' }}>
          <div style={{ padding: '16px 20px 0' }}><h3 style={h3}>Clustering method comparison</h3></div>
          <table style={{ width: '100%', borderCollapse: 'collapse' }}>
            <thead><tr style={{ background: '#F8F7F2' }}>{['Method', 'Clusters', 'Silhouette ↑', 'Davies-Bouldin ↓', 'Noise'].map(h => <th key={h} style={th}>{h}</th>)}</tr></thead>
            <tbody>{Object.entries(q).map(([m, v]) => (
              <tr key={m} style={{ borderBottom: '1px solid #F0EEE7', background: m === data.method ? '#E8F1F4' : 'transparent' }}>
                <td style={{ ...td, fontWeight: 700, color: COLORS.ink }}>{m}</td><td style={td}>{v.n_clusters}</td>
                <td style={td}>{v.silhouette == null ? '–' : v.silhouette.toFixed(3)}</td><td style={td}>{v.davies_bouldin == null ? '–' : v.davies_bouldin.toFixed(3)}</td><td style={td}>{pct(v.noise_share, 1)}</td>
              </tr>))}</tbody>
          </table>
          <div style={{ padding: '10px 16px', fontSize: 11, color: COLORS.slate }}>Production method: {data.method}. DBSCAN eps derived from the 90th percentile k-distance.</div>
        </Card>
        {data.value_segments?.length > 0 && (
          <Card style={{ padding: 0, overflow: 'hidden' }}>
            <div style={{ padding: '16px 20px 0' }}><h3 style={h3}>{data.value_estimated ? 'Value tiers (estimated from spend)' : 'Value segments (from dataset)'} <span style={{ fontSize: 11, color: COLORS.slate, fontWeight: 400 }}>· history, incl. customers who left</span></h3></div>
            <div style={{ overflowX: 'auto' }}><table style={{ width: '100%', borderCollapse: 'collapse' }}>
              <thead><tr style={{ background: '#F8F7F2' }}>{['Segment', 'Customers', 'Left', ...Object.keys(data.value_segments[0]).filter(k => k.startsWith('avg_')).slice(0, 5).map(short)].map(h => <th key={h} style={th}>{h}</th>)}</tr></thead>
              <tbody>{data.value_segments.map(s => (
                <tr key={s.segment} style={{ borderBottom: '1px solid #F0EEE7' }}>
                  <td style={{ ...td, fontWeight: 700, color: segmentColor(s.segment, COLORS.ink) }}>{s.segment}</td><td style={td}>{num(s.customers)}</td><td style={td}>{pct(s.churn_rate)}</td>
                  {Object.keys(s).filter(k => k.startsWith('avg_')).slice(0, 5).map(k => <td key={k} style={td}>{Number(s[k]).toFixed(2)}</td>)}
                </tr>))}</tbody></table></div>
          </Card>
        )}
      </div>
    </div>
  );
}
