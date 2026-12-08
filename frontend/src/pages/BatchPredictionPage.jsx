import { useEffect, useMemo, useRef, useState } from 'react';
import { Download, Search, Upload, X } from 'lucide-react';
import { api } from '../api';
import { useModel } from '../ModelContext';
import { UPLOAD_ACCEPT } from '../constants';
import { Card, ErrorBox, PageHeader, RiskBadge } from '../components/ui';
import InsightCard from '../components/InsightCard';
import { COLORS, btnGhost, btnPrimary, num, pct, riskColor, td, th } from '../theme';

const MAX_COLS = 6;   // önizlemede ilk N kolon (jenerik: veri setine özgü ad yok)

export default function BatchPredictionPage({ goTo }) {
  const { settings, refresh, job, setJob } = useModel();
  const [asCurrent, setAsCurrent] = useState(false);
  const fileRef = useRef();
  const [sel, setSel] = useState(() => new Set());   // hand-picked customer ids
  const [level, setLevel] = useState(null);          // or: every customer of one risk level (whole file, not only the preview)
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const [filter, setFilter] = useState('all');
  const [search, setSearch] = useState('');

  const upload = async (file) => {
    if (!file) return;
    setBusy(true); setError(null);
    try {
      const prev = job;
      setJob(await api.predictBatch(file, asCurrent)); setSel(new Set()); setLevel(null);
      if (prev) await api.discardJob(prev.job_id).catch(() => {});      // the previous list is not kept on the server
      await refresh();
    } catch (e) { setError(e.message); } finally { setBusy(false); }
  };

  // the switch works at any time: before the upload it sets how the next file is treated, after it moves the loaded list
  const setEverywhere = async (on) => {
    setAsCurrent(on);
    if (!job) return;
    try { await api.showJobEverywhere(job.job_id, on); setJob({ ...job, is_current: on }); await refresh(); } catch (e) { setError(e.message); }
  };

  const close = async () => {
    await api.discardJob(job.job_id).catch(() => {});
    setJob(null); setSel(new Set()); setLevel(null); await refresh();
  };

  const rows = useMemo(() => {
    if (!job) return [];
    let d = job.preview;
    if (filter !== 'all') d = d.filter(r => r.risk_level === filter);
    if (search) d = d.filter(r => JSON.stringify(r).toLowerCase().includes(search.toLowerCase()));
    return [...d].sort((a, b) => b.churn_prob - a.churn_prob);
  }, [job, filter, search]);

  const idCol = job?.id_column;
  const idOf = r => String(r[idCol]);
  const toggle = id => { setLevel(null); setSel(s => { const n = new Set(level ? job.preview.filter(r => r.risk_level === level).map(idOf) : s); n.has(id) ? n.delete(id) : n.add(id); return n; }); };
  const picked = r => level ? r.risk_level === level : sel.has(idOf(r));
  const count = level ? (job?.risk_counts[level] || 0) : sel.size;
  const group = level ? { job_id: job?.job_id, risk_level: level } : { job_id: job?.job_id, ids: [...sel] };
  useEffect(() => { fileRef.current && (fileRef.current.value = ''); }, [job]);

  const cols = job ? job.columns.filter(c => !['churn_prob', 'risk_level', 'flagged', 'suggested_action'].includes(c)).slice(0, MAX_COLS) : [];

  return (
    <div>
      <PageHeader title="Score a list" subtitle="Upload a customer file (xlsx/csv with the same columns as the active dataset); every row is scored by the active model"
        right={<div style={{ display: 'flex', gap: 10, alignItems: 'center', flexShrink: 0 }}>
          <label style={{ fontSize: 12.5, color: '#545C56', display: 'inline-flex', alignItems: 'center', gap: 6, whiteSpace: 'nowrap' }} title="Off: the list is only analysed on this page. On: Overview, Segments and Retention plan also switch to this list until you close it.">
            <input type="checkbox" checked={job ? !!job.is_current : asCurrent} onChange={e => setEverywhere(e.target.checked)} />Show this list on Overview, Segments and Retention plan</label>
          <input ref={fileRef} type="file" accept={UPLOAD_ACCEPT} style={{ display: 'none' }} onChange={e => upload(e.target.files[0])} />
          <button style={btnGhost} onClick={() => fileRef.current.click()} disabled={busy}><Upload size={14} />{busy ? 'Scoring…' : 'Upload file'}</button>
          {job && <a href={api.jobDownloadUrl(job.job_id)} style={{ ...btnPrimary, textDecoration: 'none' }}><Download size={14} />Save results (CSV)</a>}
          {job && <button style={btnGhost} onClick={close} title="Remove this list from the page and from the server"><X size={14} />Close list</button>}
        </div>} />

      {error && <div style={{ marginBottom: 16 }}><ErrorBox error={error} /></div>}

      {!job && !error && (
        <div style={{ background: '#F8F7F2', borderRadius: 12, padding: 48, border: '1px dashed #CFD3CB', textAlign: 'center', color: '#9AA19A', fontSize: 14 }}>
          <Upload size={40} strokeWidth={1.5} /><p>Upload a csv or xlsx file with the raw columns of the active dataset. A target column, if present, is ignored.</p>
        </div>
      )}

      {job && !job.is_current && (
        <div style={{ marginBottom: 16, padding: '10px 16px', borderRadius: 10, background: '#F8F7F2', border: `1px solid ${COLORS.border}`, fontSize: 13, color: '#3A423D' }}>
          <strong>{job.filename || 'This list'}</strong> is a working copy: it stays here while you move between pages and is removed when you close it or upload another list. Overview, Segments and Retention plan still show the default list; tick the box above to switch them to this one. To keep the results, use <strong>Save results (CSV)</strong>; the file is downloaded to your computer with the score, risk level and suggested action of every customer.
        </div>
      )}
      {job?.is_current && (
        <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 16, padding: '10px 16px', borderRadius: 10, background: '#EEF5F7', border: '1px solid #C9DEE5', fontSize: 13, color: '#3A423D' }}>
          <span style={{ flex: 1 }}>This list is now the <strong>current customer base</strong>: Overview, Segments and Retention plan show these {num(job.n_rows)} customers until you close the list.</span>
          <button style={btnGhost} onClick={() => goTo('dashboard')}>Open overview</button>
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
            <button className="btn-ghost" style={btnGhost} disabled={!job.risk_counts.High} onClick={() => { setLevel('High'); setSel(new Set()); }}>Select all High risk ({num(job.risk_counts.High || 0)})</button>
            {count > 0 && <button style={btnGhost} onClick={() => { setLevel(null); setSel(new Set()); }}>Clear selection</button>}
            {['all', 'High', 'Medium', 'Low'].map(f => (
              <button key={f} onClick={() => setFilter(f)} style={{ padding: '8px 16px', borderRadius: 8, border: filter === f ? `2px solid ${COLORS.blue}` : `1px solid ${COLORS.border}`, background: filter === f ? '#E8F1F4' : '#fff', fontSize: 12, fontWeight: 600, color: filter === f ? COLORS.blue : COLORS.slate, cursor: 'pointer' }}>
                {f === 'all' ? 'All' : `${f} Risk`}
              </button>
            ))}
          </div>
          {count > 0 && (
            <div style={{ marginBottom: 16 }}>
              <InsightCard key={JSON.stringify(group)} scope="group" model={job.model} payload={group} compact
                title={`Advice for ${level ? `all ${num(count)} ${level} risk customers` : `${num(count)} selected customer${count > 1 ? 's' : ''}`}`}
                hint="One retention playbook for the whole selection: what these customers have in common, what drives their risk and what to do first. The cost is one request, whether 10 or 1,000,000 customers are selected." />
            </div>
          )}
          <Card style={{ padding: 0, overflow: 'hidden' }}>
            <div style={{ overflowX: 'auto' }}>
              <table style={{ width: '100%', borderCollapse: 'collapse' }}>
                <thead><tr style={{ background: '#F8F7F2' }}><th style={{ ...th, width: 28 }} />{[...cols, 'churn %', 'risk', 'flagged', ''].map((h, i) => <th key={i} style={th}>{h}</th>)}</tr></thead>
                <tbody>
                  {rows.map((r, i) => (
                    <tr key={i} style={{ borderBottom: '1px solid #F0EEE7', background: i % 2 ? '#FBFAF7' : '#fff' }}>
                      <td style={td}><input type="checkbox" aria-label={`Select ${idOf(r)}`} checked={picked(r)} onChange={() => toggle(idOf(r))} /></td>
                      {cols.map(c => <td key={c} style={td}>{typeof r[c] === 'number' ? Number(r[c]).toFixed(Number.isInteger(r[c]) ? 0 : 2) : String(r[c])}</td>)}
                      <td style={{ ...td, fontWeight: 700, color: riskColor(r.risk_level) }}>{pct(r.churn_prob)}</td>
                      <td style={td}><RiskBadge risk={r.risk_level} /></td>
                      <td style={td}>{r.flagged ? '✓' : ''}</td>
                      <td style={{ ...td, whiteSpace: 'nowrap' }}><button className="linklike" onClick={() => goTo('single', idOf(r))}>Why? What to do?</button></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div style={{ padding: '10px 16px', background: '#F8F7F2', borderTop: `1px solid ${COLORS.border}`, fontSize: 12, color: COLORS.slate, display: 'flex', justifyContent: 'space-between' }}>
              <span>{rows.length} of {Math.min(200, job.n_rows)} preview rows (highest risk first) · full file via Export</span><span>{job.filename ? `${job.filename} · ` : ''}model {job.model}</span>
            </div>
          </Card>
        </>
      )}
    </div>
  );
}
