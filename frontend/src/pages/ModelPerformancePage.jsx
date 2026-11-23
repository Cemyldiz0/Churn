import { useState } from 'react';
import { CheckCircle } from 'lucide-react';
import { api, useApi } from '../api';
import { Card, ErrorBox, Loading, PageHeader, Tabs } from '../components/ui';
import { LineChart } from '../components/charts';
import { COLORS, h3, num, pct, td, th } from '../theme';

const EXP_LABEL = { core: 'Core (no derived value columns)', with_derived: 'Core + derived columns', behavioral: 'Behavioural (no spending)' };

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
      <PageHeader title="Model performance" subtitle={`${data.dataset} · ${data.n_train} train / ${data.n_test} held-out test · ${data.cv_folds}-fold stratified CV · ${data.generated_at}${data.compare ? '' : ' · production algorithm only (run --compare for the full benchmark)'}`} />
      <Card style={{ padding: 0, overflow: 'hidden', marginBottom: 20 }}>
        <div style={{ padding: '16px 20px', display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10 }}>
          <h3 style={{ ...h3, margin: 0 }}>Experiment comparison · {e.n_features} features</h3><Tabs options={exps} value={curExp} onChange={setExp} />
        </div>
        <table style={{ width: '100%', borderCollapse: 'collapse' }}>
          <thead><tr style={{ background: '#F8FAFC' }}>{['Model', 'CV ROC-AUC', 'CV PR-AUC', 'CV F1', 'Test ROC-AUC', 'Test F1', 'Test recall', 'Precision@20%', 'Recall@20%', 'Fit (s)'].map(h => <th key={h} style={th}>{h}</th>)}</tr></thead>
          <tbody>{models.map(([name, m], i) => (
            <tr key={name} style={{ borderBottom: '1px solid #F1F5F9', background: i === 0 ? '#EFF6FF' : 'transparent' }}>
              <td style={{ ...td, fontWeight: i === 0 ? 700 : 500, color: COLORS.ink }}>{i === 0 && <CheckCircle size={13} color={COLORS.blue} style={{ marginRight: 6, verticalAlign: -2 }} />}{name}</td>
              <td style={td}>{m.cv.roc_auc.mean.toFixed(4)} <span style={{ color: '#94A3B8', fontSize: 11 }}>±{m.cv.roc_auc.std.toFixed(4)}</span></td>
              <td style={td}>{m.cv.pr_auc.mean.toFixed(4)}</td><td style={td}>{m.cv.f1.mean.toFixed(4)}</td><td style={td}>{m.test.roc_auc.toFixed(4)}</td><td style={td}>{m.test.f1.toFixed(4)}</td><td style={td}>{m.test.recall.toFixed(4)}</td>
              <td style={td}>{pct(m.test.precision_at_top20)}</td><td style={td}>{pct(m.test.recall_at_top20)}</td><td style={td}>{m.fit_seconds}</td>
            </tr>))}</tbody>
        </table>
        <div style={{ padding: '10px 16px', background: '#F8FAFC', fontSize: 12, color: COLORS.slate }}>{EXP_LABEL[curExp] || curExp} · best by CV ROC-AUC: <strong>{e.best_by_cv_auc}</strong>.</div>
      </Card>
      <div style={{ display: 'flex', gap: 10, alignItems: 'center', marginBottom: 12 }}>
        <span style={{ fontSize: 13, fontWeight: 600, color: COLORS.ink }}>Deployed model diagnostics:</span><Tabs options={regs} value={curReg} onChange={setReg} />
        <span style={{ fontSize: 12, color: COLORS.slate }}>{r.label} · {r.experiment}/{r.algorithm}</span>
      </div>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: 20, marginBottom: 20 }}>
        <Card>
          <h3 style={h3}>Confusion matrix (test, threshold 0.5)</h3>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 4, maxWidth: 240, margin: '0 auto' }}>
            {[['True neg', cm.tn, '#D1FAE5', '#059669'], ['False pos', cm.fp, '#FEE2E2', '#DC2626'], ['False neg', cm.fn, '#FEF3C7', '#D97706'], ['True pos', cm.tp, '#D1FAE5', '#059669']].map(([l, v, bg, c]) => (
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
          series={[{ key: 'precision', label: 'Precision', color: COLORS.blue }, { key: 'recall', label: 'Recall', color: COLORS.high }, { key: 'f1', label: 'F1', color: COLORS.purple }, { key: 'flagged', label: 'Flagged', color: '#94A3B8', dashed: true, axis: 'right' }]} /></Card>
    </div>
  );
}
