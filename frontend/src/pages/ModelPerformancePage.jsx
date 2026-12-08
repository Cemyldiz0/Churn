import { useState } from 'react';
import { CheckCircle } from 'lucide-react';
import { api, useApi } from '../api';
import { Card, ErrorBox, Loading, PageHeader, Tabs } from '../components/ui';
import { LineChart, TrendChart } from '../components/charts';
import { useModel } from '../ModelContext';
import { EXPERIMENT_LABELS as EXP_LABEL } from '../constants';
import { COLORS, h3, label, num, pct, td, th } from '../theme';

/** The track record in the customer's own terms: "we can contact N people" -> how many real leavers that reaches. */
function Capacity() {
  const { settings, popKey } = useModel();
  const model = settings?.active_model;
  const { data } = useApi(() => api.backtest(model), [model, popKey]);
  const [share, setShare] = useState(20);
  if (!data) return null;
  const g = data.gain[share - 1], base = data.leavers / data.n_test;
  const stat = (l, v, sub, c = COLORS.ink) => (
    <div style={{ padding: '12px 14px', background: '#F8F7F2', borderRadius: 8 }}><div style={{ fontSize: 11.5, color: COLORS.slate }}>{l}</div>
      <div style={{ fontSize: 22, fontWeight: 680, letterSpacing: -0.5, color: c, margin: '2px 0' }}>{v}</div><div style={{ fontSize: 11.5, color: COLORS.slate }}>{sub}</div></div>);
  return (
    <>
      <Card style={{ marginBottom: 20 }}>
        <h3 style={{ ...h3, marginBottom: 4 }}>How many customers can you contact?</h3>
        <p style={{ fontSize: 12.5, color: COLORS.slate, margin: '0 0 16px', lineHeight: 1.5 }}>Measured on {num(data.n_test)} past customers the model never saw during training ({num(data.leavers)} of them left). Cuvio ranks them by risk; you contact from the top down.</p>
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1.25fr', gap: 28, alignItems: 'center' }}>
          <div>
            <label style={label}>We can contact the riskiest <strong style={{ color: COLORS.blue }}>{share}%</strong> of customers</label>
            <input type="range" min={1} max={100} value={share} onChange={e => setShare(+e.target.value)} style={{ width: '100%' }} />
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: 10, marginTop: 14 }}>
              {stat('Contacted', num(g.contacted), `≈ ${num(data.current_customers * share / 100)} of your current customers`)}
              {stat('Really left', num(g.leavers_reached), `${pct(g.precision, 1)} of those contacted`, COLORS.high)}
              {stat('Leavers reached', pct(g.recall, 0), `picking at random: ${pct(Math.min(1, share / 100), 0)}`, COLORS.low)}
            </div>
            <p style={{ fontSize: 12, color: COLORS.slate, margin: '12px 0 0', lineHeight: 1.5 }}>Without a model, {pct(base, 0)} of any group you contact would be leavers. At {share}% capacity the ranked list is {(g.precision / base).toFixed(1)}× better than that.</p>
          </div>
          <LineChart data={[{ share: 0, recall: 0, random: 0 }, ...data.gain.map(x => ({ ...x, random: x.share }))]} xKey="share" xDomain={[0, 1]} yDomain={[0, 1]} height={230} smooth={false}
            xFormat={v => pct(v, 0)} yFormat={v => pct(v, 0)} refX={share / 100} refXLabel="your capacity"
            series={[{ key: 'recall', label: 'Leavers reached with Cuvio', color: COLORS.blue, area: true }, { key: 'random', label: 'Contacting at random', color: '#9AA19A', dashed: true }]} />
        </div>
      </Card>
      {data.monthly_trend.length > 1 && (
        <Card style={{ marginBottom: 20 }}>
          <h3 style={{ ...h3, marginBottom: 4 }}>Churn by signup month: what happened vs what the model expected</h3>
          <p style={{ fontSize: 12.5, color: COLORS.slate, margin: '0 0 12px' }}>Each customer is scored by a model that was trained without them. The closer the two lines, the better the probabilities can be read as real rates.</p>
          <TrendChart data={data.monthly_trend} xKey="month" yFormat={v => pct(v, 0)}
            series={[{ key: 'actual', label: 'Actual churn rate', color: COLORS.blue, type: 'area' }, { key: 'predicted', label: 'Mean predicted probability', color: COLORS.high, type: 'line', dashed: true }]} />
        </Card>
      )}
    </>
  );
}

export default function ModelPerformancePage() {
  const { data, error, loading } = useApi(() => api.metrics(), []);
  const [exp, setExp] = useState(null);
  const [reg, setReg] = useState(null);
  if (error) return <ErrorBox error={error} />;
  if (loading || !data) return <Loading />;
  const exps = Object.keys(data.experiments); const curExp = exp && exps.includes(exp) ? exp : exps[0];
  const e = data.experiments[curExp];
  const models = Object.entries(e.models).sort((a, b) => b[1].cv.roc_auc.mean - a[1].cv.roc_auc.mean);
  const regs = Object.keys(data.registry); const curReg = reg && regs.includes(reg) ? reg : regs[0];
  const r = data.registry[curReg]; const cm = r.confusion_matrix;

  return (
    <div>
      <PageHeader title="Model quality" subtitle={`${data.dataset} · ${data.n_train} train / ${data.n_test} held-out test · ${data.cv_folds}-fold stratified CV · ${data.generated_at}${data.compare ? '' : ' · production algorithm only (run --compare for the full benchmark)'}`} />
      <Capacity />
      <Card style={{ padding: 0, overflow: 'hidden', marginBottom: 20 }}>
        <div style={{ padding: '16px 20px', display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10 }}>
          <h3 style={{ ...h3, margin: 0 }}>Experiment comparison · {e.n_features} features</h3><Tabs options={exps} value={curExp} onChange={setExp} />
        </div>
        <table style={{ width: '100%', borderCollapse: 'collapse' }}>
          <thead><tr style={{ background: '#F8F7F2' }}>{['Model', 'CV ROC-AUC', 'CV PR-AUC', 'CV F1', 'Test ROC-AUC', 'Test F1', 'Test recall', 'Precision@20%', 'Recall@20%', 'Fit (s)'].map(h => <th key={h} style={th}>{h}</th>)}</tr></thead>
          <tbody>{models.map(([name, m], i) => (
            <tr key={name} style={{ borderBottom: '1px solid #F0EEE7', background: i === 0 ? '#E8F1F4' : 'transparent' }}>
              <td style={{ ...td, fontWeight: i === 0 ? 700 : 500, color: COLORS.ink }}>{i === 0 && <CheckCircle size={13} color={COLORS.blue} style={{ marginRight: 6, verticalAlign: -2 }} />}{name}</td>
              <td style={td}>{m.cv.roc_auc.mean.toFixed(4)} <span style={{ color: '#9AA19A', fontSize: 11 }}>±{m.cv.roc_auc.std.toFixed(4)}</span></td>
              <td style={td}>{m.cv.pr_auc.mean.toFixed(4)}</td><td style={td}>{m.cv.f1.mean.toFixed(4)}</td><td style={td}>{m.test.roc_auc.toFixed(4)}</td><td style={td}>{m.test.f1.toFixed(4)}</td><td style={td}>{m.test.recall.toFixed(4)}</td>
              <td style={td}>{pct(m.test.precision_at_top20)}</td><td style={td}>{pct(m.test.recall_at_top20)}</td><td style={td}>{m.fit_seconds}</td>
            </tr>))}</tbody>
        </table>
        <div style={{ padding: '10px 16px', background: '#F8F7F2', fontSize: 12, color: COLORS.slate }}>{EXP_LABEL[curExp] || curExp} · best by CV ROC-AUC: <strong>{e.best_by_cv_auc}</strong>.</div>
      </Card>
      <div style={{ display: 'flex', gap: 10, alignItems: 'center', marginBottom: 12 }}>
        <span style={{ fontSize: 13, fontWeight: 600, color: COLORS.ink }}>Deployed model diagnostics:</span><Tabs options={regs} value={curReg} onChange={setReg} />
        <span style={{ fontSize: 12, color: COLORS.slate }}>{r.label} · {r.experiment}/{r.algorithm}</span>
      </div>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: 20, marginBottom: 20 }}>
        <Card>
          <h3 style={h3}>Confusion matrix (test, threshold 0.5)</h3>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 4, maxWidth: 240, margin: '0 auto' }}>
            {[['True neg', cm.tn, '#DCEEE3', '#2F7650'], ['False pos', cm.fp, '#F8E1DB', '#B23A26'], ['False neg', cm.fn, '#F6EBCB', '#A8700F'], ['True pos', cm.tp, '#DCEEE3', '#2F7650']].map(([l, v, bg, c]) => (
              <div key={l} style={{ background: bg, padding: 16, borderRadius: 8, textAlign: 'center' }}><div style={{ fontSize: 11, color: c }}>{l}</div><div style={{ fontSize: 24, fontWeight: 700, color: c }}>{v}</div></div>))}
          </div>
        </Card>
        <Card><h3 style={h3}>ROC curve (AUC {r.test.roc_auc.toFixed(4)})</h3>
          <LineChart data={r.roc_curve} xKey="fpr" xDomain={[0, 1]} yDomain={[0, 1]} refDiagonal height={200} showLegend={false} smooth={false} xFormat={v => v.toFixed(2)} yFormat={v => v.toFixed(2)}
            series={[{ key: 'tpr', label: 'TPR', color: COLORS.blue, area: true }]} /></Card>
        <Card><h3 style={h3}>Calibration (quantile bins)</h3>
          <LineChart data={r.calibration} xKey="predicted" xDomain={[0, 1]} yDomain={[0, 1]} refDiagonal height={200} showLegend={false} xFormat={v => v.toFixed(2)} yFormat={v => v.toFixed(2)}
            series={[{ key: 'actual', label: 'Observed rate', color: COLORS.purple, dots: true }]} /></Card>
      </div>
      <Card><h3 style={h3}>Threshold sweep (test set) – precision / recall / F1, flagged customers on the right axis</h3>
        <LineChart data={r.threshold_sweep} xKey="threshold" yDomain={[0, 1]} height={220} xFormat={v => v.toFixed(2)} yFormat={v => v.toFixed(2)} rightFormat={v => num(v)}
          series={[{ key: 'precision', label: 'Precision', color: COLORS.blue }, { key: 'recall', label: 'Recall', color: COLORS.high }, { key: 'f1', label: 'F1', color: COLORS.purple }, { key: 'flagged', label: 'Flagged', color: '#9AA19A', dashed: true, axis: 'right' }]} /></Card>
    </div>
  );
}
