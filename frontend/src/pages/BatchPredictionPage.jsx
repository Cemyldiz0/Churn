import { useMemo, useRef, useState } from 'react';
import { Download, Search, Upload } from 'lucide-react';
import { api } from '../api';
import { useModel } from '../ModelContext';
import { UPLOAD_ACCEPT } from '../constants';
import { Card, ErrorBox, PageHeader, RiskBadge } from '../components/ui';
import { COLORS, btnGhost, btnPrimary, num, pct, riskColor, td, th } from '../theme';

const MAX_COLS = 9;   // önizlemede ilk N kolon (jenerik: veri setine özgü ad yok)

export default function BatchPredictionPage() {
  const { settings } = useModel();
  const fileRef = useRef();
  const [job, setJob] = useState(null);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const [filter, setFilter] = useState('all');
  const [search, setSearch] = useState('');

  const upload = async (file) => {
    if (!file) return;
    setBusy(true); setError(null);
    try { setJob(await api.predictBatch(file)); } catch (e) { setError(e.message); } finally { setBusy(false); }
  };

  const rows = useMemo(() => {
    if (!job) return [];
    let d = job.preview;
    if (filter !== 'all') d = d.filter(r => r.risk_level === filter);
    if (search) d = d.filter(r => JSON.stringify(r).toLowerCase().includes(search.toLowerCase()));
    return [...d].sort((a, b) => b.churn_prob - a.churn_prob);
  }, [job, filter, search]);

  const cols = job ? job.columns.filter(c => !['churn_prob', 'risk_level', 'flagged'].includes(c)).slice(0, MAX_COLS) : [];

  return (
    <div>
      <PageHeader title="Score a list" subtitle="Upload a customer file (xlsx/csv with the same columns as the active dataset); every row is scored by the active model"
        right={<div style={{ display: 'flex', gap: 8 }}>
          <input ref={fileRef} type="file" accept={UPLOAD_ACCEPT} style={{ display: 'none' }} onChange={e => upload(e.target.files[0])} />
          <button style={btnGhost} onClick={() => fileRef.current.click()} disabled={busy}><Upload size={14} />{busy ? 'Scoring…' : 'Upload file'}</button>
          {job && <a href={api.jobDownloadUrl(job.job_id)} style={{ ...btnPrimary, textDecoration: 'none' }}><Download size={14} />Export CSV</a>}
        </div>} />

      {error && <div style={{ marginBottom: 16 }}><ErrorBox error={error} /></div>}

      {!job && !error && (
        <div style={{ background: '#F8F7F2', borderRadius: 12, padding: 48, border: '1px dashed #CFD3CB', textAlign: 'center', color: '#9AA19A', fontSize: 14 }}>
          <Upload size={40} strokeWidth={1.5} /><p>Upload a csv / xlsx / parquet file with the raw columns of the active dataset. A target column, if present, is ignored.</p>
        </div>
      )}

      {job && (
        <>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(5,1fr)', gap: 12, marginBottom: 16 }}>
            {[['Rows scored', num(job.n_rows)], ['High risk', num(job.risk_counts.High || 0)], ['Medium risk', num(job.risk_counts.Medium || 0)],
              ['Low risk', num(job.risk_counts.Low || 0)], ['Flagged at threshold ' + settings?.threshold, num(job.flagged)]].map(([l, v]) => (
              <Card key={l} style={{ padding: '14px 18px' }}><div style={{ fontSize: 11, color: COLORS.slate, fontWeight: 600, textTransform: 'uppercase' }}>{l}</div><div style={{ fontSize: 22, fontWeight: 700, color: COLORS.ink }}>{v}</div></Card>
            ))}
          </div>
          <div style={{ display: 'flex', gap: 12, marginBottom: 14 }}>
            <div style={{ position: 'relative', flex: 1 }}>
              <Search size={16} style={{ position: 'absolute', left: 12, top: 10, color: '#9AA19A' }} />
              <input placeholder="Search in preview…" value={search} onChange={e => setSearch(e.target.value)} style={{ width: '100%', padding: '8px 12px 8px 36px', borderRadius: 8, border: `1px solid ${COLORS.border}`, fontSize: 13, boxSizing: 'border-box' }} />
            </div>
            {['all', 'High', 'Medium', 'Low'].map(f => (
              <button key={f} onClick={() => setFilter(f)} style={{ padding: '8px 16px', borderRadius: 8, border: filter === f ? `2px solid ${COLORS.blue}` : `1px solid ${COLORS.border}`, background: filter === f ? '#E8F1F4' : '#fff', fontSize: 12, fontWeight: 600, color: filter === f ? COLORS.blue : COLORS.slate, cursor: 'pointer' }}>
                {f === 'all' ? 'All' : `${f} Risk`}
              </button>
            ))}
          </div>
          <Card style={{ padding: 0, overflow: 'hidden' }}>
            <div style={{ overflowX: 'auto' }}>
              <table style={{ width: '100%', borderCollapse: 'collapse' }}>
                <thead><tr style={{ background: '#F8F7F2' }}>{[...cols, 'churn %', 'risk', 'flagged'].map(h => <th key={h} style={th}>{h}</th>)}</tr></thead>
                <tbody>
                  {rows.map((r, i) => (
                    <tr key={i} style={{ borderBottom: '1px solid #F0EEE7', background: i % 2 ? '#FBFAF7' : '#fff' }}>
                      {cols.map(c => <td key={c} style={td}>{typeof r[c] === 'number' ? Number(r[c]).toFixed(Number.isInteger(r[c]) ? 0 : 2) : String(r[c])}</td>)}
                      <td style={{ ...td, fontWeight: 700, color: riskColor(r.risk_level) }}>{pct(r.churn_prob)}</td>
                      <td style={td}><RiskBadge risk={r.risk_level} /></td>
                      <td style={td}>{r.flagged ? '✓' : ''}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div style={{ padding: '10px 16px', background: '#F8F7F2', borderTop: `1px solid ${COLORS.border}`, fontSize: 12, color: COLORS.slate, display: 'flex', justifyContent: 'space-between' }}>
              <span>{rows.length} of {Math.min(200, job.n_rows)} preview rows · full file via Export</span><span>job {job.job_id} · model {job.model}</span>
            </div>
          </Card>
        </>
      )}
    </div>
  );
}
