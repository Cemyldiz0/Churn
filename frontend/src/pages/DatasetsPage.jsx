// Datasets: yükle → (NLP taslağı) → Kolon İnceleme'de onayla → eğit → etkinleştir. Eğitim arka plan işidir; ilerleme 1 sn'de bir sorulur.
import { useEffect, useRef, useState } from 'react';
import { CheckCircle, Database, Play, RefreshCw, Trash2, Upload } from 'lucide-react';
import { api, useApi } from '../api';
import { useModel } from '../ModelContext';
import { Card, ErrorBox, Loading, PageHeader } from '../components/ui';
import { COLORS, btnGhost, btnPrimary, h3, input, num, td, th } from '../theme';

const STATUS = {
  uploaded: ['Uploaded', '#F0EEE7', '#6F776F'], analyzed: ['Needs review', '#F6EBCB', '#8C5A0C'], approved: ['Approved', '#D3E5EB', '#123C4A'],
  training: ['Training…', '#F1E8EF', '#5E3A59'], trained: ['Trained', '#DCEEE3', '#256142'], failed: ['Failed', '#F8E1DB', '#96301F'],
};
const Badge = ({ s }) => { const [t, bg, c] = STATUS[s] || [s, '#F0EEE7', '#6F776F']; return <span style={{ padding: '3px 10px', borderRadius: 20, fontSize: 11, fontWeight: 600, background: bg, color: c }}>{t}</span>; };

export default function DatasetsPage({ datasetId, setDatasetId, goTo }) {
  const { refresh } = useModel();
  const list = useApi(() => api.datasets(), []);
  const [busy, setBusy] = useState(null); const [error, setError] = useState(null);
  const [target, setTarget] = useState(''); const [useLlm, setUseLlm] = useState(true); const [compare, setCompare] = useState(false);
  const fileRef = useRef();
  const rows = list.data?.datasets || [];
  const training = rows.some(r => r.status === 'training');

  useEffect(() => {            // eğitim sürerken listeyi yenile; bitince aktif model bilgisi de tazelenir
    if (!training) return undefined;
    const t = setInterval(() => list.reload(), 1000);
    return () => { clearInterval(t); refresh(); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [training]);

  const run = async (key, fn) => { setBusy(key); setError(null); try { await fn(); } catch (e) { setError(e.message); } finally { setBusy(null); list.reload(); } };
  const upload = (file) => file && run('upload', async () => {
    const d = await api.uploadDataset(file, target.trim() || undefined, useLlm);
    setDatasetId(d.id);
    if (d.error) setError(`${d.name}: ${d.error}`); else goTo('review');
  });

  if (list.error) return <ErrorBox error={list.error} />;
  if (list.loading && !list.data) return <Loading text="Loading datasets…" />;
  const active = list.data.active;

  return (
    <div>
      <PageHeader title="Datasets" subtitle="Upload any churn table. Columns are understood automatically, you confirm, a model is trained." />
      <Card style={{ marginBottom: 20 }}>
        <h3 style={{ ...h3, display: 'flex', alignItems: 'center', gap: 8 }}><Upload size={16} color={COLORS.blue} />Upload a dataset</h3>
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 240px auto', gap: 12, alignItems: 'end' }}>
          <div onDragOver={e => e.preventDefault()} onDrop={e => { e.preventDefault(); upload(e.dataTransfer.files[0]); }} onClick={() => fileRef.current.click()}
            style={{ border: '1.5px dashed #CFD3CB', borderRadius: 10, padding: '18px 16px', textAlign: 'center', color: COLORS.slate, fontSize: 13, cursor: 'pointer', background: '#F8F7F2' }}>
            {busy === 'upload' ? 'Profiling columns and drafting the manifest…' : 'Drop an Excel / CSV file here, or click to choose (.xlsx, .csv, .parquet)'}
            <input ref={fileRef} type="file" accept=".xlsx,.xls,.csv,.tsv,.parquet" hidden onChange={e => { upload(e.target.files[0]); e.target.value = ''; }} />
          </div>
          <div><label style={{ fontSize: 12, fontWeight: 600, color: '#545C56', display: 'block', marginBottom: 4 }}>Target column (optional)</label>
            <input style={input} placeholder="auto-detect" value={target} onChange={e => setTarget(e.target.value)} /></div>
          <label style={{ fontSize: 12, color: '#545C56', display: 'flex', alignItems: 'center', gap: 6, paddingBottom: 8 }} title="Only column names and masked sample values are sent, never rows">
            <input type="checkbox" checked={useLlm} onChange={e => setUseLlm(e.target.checked)} />Ask Claude about unclear columns</label>
        </div>
        {error && <div style={{ marginTop: 12 }}><ErrorBox error={error} /></div>}
      </Card>

      <Card style={{ padding: 0, overflow: 'hidden' }}>
        <div style={{ padding: '16px 24px', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <h3 style={{ ...h3, margin: 0, display: 'flex', alignItems: 'center', gap: 8 }}><Database size={16} color={COLORS.purple} />Your datasets</h3>
          <span style={{ fontSize: 12, color: COLORS.slate }}>
            Serving: <strong>{active ? (active.builtin ? `${active.name} (built-in)` : active.name) : 'nothing yet'}</strong>
            {active && !active.builtin && <button style={{ ...btnGhost, marginLeft: 10, padding: '4px 10px' }} onClick={() => run('builtin', async () => { await api.activateBuiltin(); await refresh(); })}>Switch to built-in</button>}
          </span>
        </div>
        {rows.length === 0 ? <p style={{ padding: '0 24px 24px', fontSize: 13, color: COLORS.slate }}>No uploaded datasets yet.</p> : (
          <table style={{ width: '100%', borderCollapse: 'collapse' }}>
            <thead><tr>{['Dataset', 'Size', 'Target', 'Status', ''].map(h => <th key={h} style={th}>{h}</th>)}</tr></thead>
            <tbody>{rows.map(r => (
              <tr key={r.id} style={{ borderTop: `1px solid ${COLORS.border}`, background: r.id === datasetId ? '#F8F7F2' : '#fff' }}>
                <td style={td}><div style={{ fontWeight: 600, color: COLORS.ink }}>{r.name}{r.active && <CheckCircle size={13} color={COLORS.low} style={{ marginLeft: 6, verticalAlign: -2 }} />}</div>
                  <div style={{ fontSize: 11, color: '#9AA19A' }}>{r.filename} · {r.created_at.replace('T', ' ')}</div></td>
                <td style={td}>{num(r.rows)} × {r.columns}</td>
                <td style={td}>{r.target || '–'}</td>
                <td style={td}><Badge s={r.status} />
                  {r.status === 'training' && r.job && <div style={{ marginTop: 6, width: 170 }}>
                    <div style={{ height: 6, background: '#F1E8EF', borderRadius: 3, overflow: 'hidden' }}><div style={{ width: `${r.job.percent}%`, height: '100%', background: COLORS.purple, transition: 'width .5s' }} /></div>
                    <div style={{ fontSize: 11, color: COLORS.slate, marginTop: 3 }}>{r.job.percent}% · {r.job.step}</div></div>}
                  {r.status === 'trained' && r.job?.registry?.production && <div style={{ fontSize: 11, color: COLORS.slate, marginTop: 4 }}>test AUC {r.job.registry.production.test.roc_auc.toFixed(3)}{r.job.registry.behavioral ? ` · without spend ${r.job.registry.behavioral.test.roc_auc.toFixed(3)}` : ''}</div>}
                  {r.error && <div style={{ fontSize: 11, color: '#96301F', marginTop: 4, maxWidth: 260 }}>{r.error}</div>}</td>
                <td style={{ ...td, textAlign: 'right', whiteSpace: 'nowrap' }}>
                  <button style={btnGhost} onClick={() => { setDatasetId(r.id); goTo('review'); }}>Review columns</button>{' '}
                  <button style={btnGhost} onClick={() => { setDatasetId(r.id); goTo('columns'); }}>Charts</button>{' '}
                  {(r.status === 'approved' || r.status === 'trained' || r.status === 'failed') &&
                    <button style={{ ...btnPrimary, padding: '8px 14px', fontSize: 12 }} disabled={!!busy} onClick={() => run(r.id, () => api.trainDataset(r.id, { compare }))}><Play size={13} />{r.status === 'approved' ? 'Train' : 'Retrain'}</button>}{' '}
                  {r.status === 'trained' && !r.active && <button style={btnGhost} disabled={!!busy} onClick={() => run(r.id, async () => { await api.activateDataset(r.id); await refresh(); })}><RefreshCw size={12} />Use</button>}{' '}
                  {r.status !== 'training' && <button style={{ ...btnGhost, color: '#96301F' }} title="Delete dataset and its models" disabled={!!busy}
                    onClick={() => window.confirm(`Delete "${r.name}" and its trained models?`) && run(r.id, async () => { await api.deleteDataset(r.id); if (r.id === datasetId) setDatasetId(null); await refresh(); })}><Trash2 size={12} /></button>}
                </td>
              </tr>))}</tbody>
          </table>)}
        <div style={{ padding: '12px 24px', borderTop: `1px solid ${COLORS.border}`, fontSize: 12, color: COLORS.slate }}>
          <label style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}><input type="checkbox" checked={compare} onChange={e => setCompare(e.target.checked)} />
            Also compare Logistic Regression, XGBoost, LightGBM and CatBoost when training (slower; Random Forest stays the served model)</label>
        </div>
      </Card>
    </div>
  );
}
