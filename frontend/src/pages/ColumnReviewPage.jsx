// Kolon İnceleme: NLP'nin önerdiği rol / kavram / güven / gerekçe. Kullanıcı düzeltir, sonra onaylar; eğitim ancak onaydan sonra başlar.
import { useMemo, useState } from 'react';
import { AlertTriangle, CheckCircle, RotateCcw, Save } from 'lucide-react';
import { api, useApi } from '../api';
import { Card, ErrorBox, Loading, PageHeader, Tabs } from '../components/ui';
import { COLORS, btnGhost, btnPrimary, input, td, th } from '../theme';

const ROLE_COLOR = { target: '#74486E', id: '#6F776F', leakage: '#B23A26', date: '#2A7F8F', binary: '#184E60', categorical: '#184E60', ordinal: '#184E60', numeric: '#184E60', text: '#6F776F', ignore: '#9AA19A' };
const SOURCE = { rule: 'Rule', embedding: 'Embedding', llm: 'Claude', stats: 'Statistics', user: 'You', lexical: 'Dictionary' };
const WARN = { suspected_leakage: 'Almost determines the target on its own', redundant: 'Redundant copy', one_to_one: 'One-to-one with another column', high_cardinality: 'Many categories' };

const Confidence = ({ v }) => {
  const c = v >= 0.85 ? COLORS.low : v >= 0.7 ? COLORS.medium : COLORS.high;
  return <span title="How sure the system is about role and concept" style={{ display: 'inline-flex', alignItems: 'center', gap: 6, fontSize: 12, color: '#3A423D' }}>
    <span style={{ width: 44, height: 5, background: '#E3E1D9', borderRadius: 3, overflow: 'hidden' }}><span style={{ display: 'block', width: `${v * 100}%`, height: '100%', background: c }} /></span>{Math.round(v * 100)}%</span>;
};

export default function ColumnReviewPage({ datasetId, goTo }) {
  const view = useApi(() => (datasetId ? api.manifest(datasetId) : Promise.resolve(null)), [datasetId]);
  const onto = useApi(() => api.ontology(), []);
  const [edits, setEdits] = useState({}); const [filter, setFilter] = useState('All');
  const [busy, setBusy] = useState(false); const [error, setError] = useState(null); const [override, setOverride] = useState(null);
  const data = override || view.data;
  const cols = data?.manifest.columns || [];
  const shown = useMemo(() => cols.filter(c => filter === 'All' || (filter === 'Needs attention' ? c.confidence < 0.7 || c.warnings.length : filter === 'In model' ? c.use_in_model : !c.use_in_model)), [cols, filter]);

  if (!datasetId) return <><PageHeader title="Column review" /><Card><p style={{ fontSize: 13, color: COLORS.slate, margin: 0 }}>Pick or upload a dataset on the Datasets page first.</p></Card></>;
  if (view.error) return <ErrorBox error={view.error} />;
  if (view.loading || !data || !onto.data) return <Loading text="Loading manifest…" />;

  const m = data.manifest, dirty = Object.keys(edits).length > 0;
  const cur = (c, k) => (edits[c.name]?.[k] !== undefined ? edits[c.name][k] : c[k]);
  const set = (name, k, v) => setEdits(e => ({ ...e, [name]: { ...e[name], [k]: v } }));
  const act = async (fn) => { setBusy(true); setError(null); try { const r = await fn(); setOverride(r); setEdits({}); return r; } catch (e) { setError(e.message); return null; } finally { setBusy(false); } };
  const save = () => act(() => api.editManifest(datasetId, Object.entries(edits).map(([name, e]) => ({ name, ...e, concept: e.concept === undefined ? undefined : (e.concept ?? '') }))));
  const approve = async () => { if (dirty && !(await save())) return; const r = await act(() => api.approveManifest(datasetId)); if (r) goTo('datasets'); };
  const families = onto.data.families;
  const layers = data.analysis?.layers, llm = data.analysis?.llm;

  return (
    <div>
      <PageHeader title="Column review" subtitle={`${m.dataset_id} · target “${m.target.column}” (positive = ${String(m.target.positive)}) · ${data.summary.in_model} of ${cols.length} columns go into the model`}
        right={<div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
          <span style={{ fontSize: 12, fontWeight: 600, color: m.status === 'approved' ? COLORS.low : '#8C5A0C' }}>{m.status === 'approved' ? 'Approved' : 'Draft – not approved yet'}</span>
          <button style={btnGhost} disabled={busy} title="Discard edits and run the automatic analysis again" onClick={() => window.confirm('Re-run the automatic analysis? Your corrections will be lost.') && act(() => api.analyzeDataset(datasetId))}><RotateCcw size={12} />Re-analyse</button>
          <button style={btnGhost} disabled={busy || !dirty} onClick={save}><Save size={12} />Save edits{dirty ? ` (${Object.keys(edits).length})` : ''}</button>
          <button style={{ ...btnPrimary, background: COLORS.low }} disabled={busy || data.errors.length > 0} onClick={approve}><CheckCircle size={14} />{dirty ? 'Save & approve' : 'Approve manifest'}</button>
        </div>} />
      {error && <div style={{ marginBottom: 12 }}><ErrorBox error={error} /></div>}
      {data.errors.length > 0 && <div style={{ marginBottom: 12 }}><ErrorBox error={`Cannot approve yet: ${data.errors.join('; ')}`} /></div>}

      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 }}>
        <Tabs options={['All', 'Needs attention', 'In model', 'Excluded']} value={filter} onChange={setFilter} />
        <span style={{ fontSize: 12, color: COLORS.slate }}>
          Layers: rules ✓ · embedding {layers?.embedding ? '✓' : '✗'} · Claude {llm?.called ? (llm.error ? `error (${llm.error})` : `✓ asked about ${llm.candidates.length} column(s)`) : (layers?.llm ? 'not needed' : 'off')}
        </span>
      </div>

      <Card style={{ padding: 0, overflow: 'auto' }}>
        <table style={{ width: '100%', borderCollapse: 'collapse', minWidth: 1050 }}>
          <thead><tr>{['Column', 'Role', 'Concept', 'In model', 'Confidence', 'Decided by', 'Why'].map(h => <th key={h} style={th}>{h}</th>)}</tr></thead>
          <tbody>{shown.map(c => {
            const role = cur(c, 'role'), edited = !!edits[c.name];
            const modelRole = onto.data.model_roles.includes(role);
            return (
              <tr key={c.name} style={{ borderTop: `1px solid ${COLORS.border}`, background: edited ? '#FBF6E6' : '#fff' }}>
                <td style={{ ...td, maxWidth: 240 }}><div style={{ fontWeight: 600, color: COLORS.ink, wordBreak: 'break-word' }}>{c.name}</div>
                  <div style={{ fontSize: 11, color: '#9AA19A' }}>{c.dtype} · {c.n_unique} unique{c.standardized ? ' · z-scored' : ''}{c.derived ? ' · derived' : ''}</div></td>
                <td style={td}><select value={role} onChange={e => set(c.name, 'role', e.target.value)} style={{ ...input, width: 122, color: ROLE_COLOR[role], fontWeight: 600 }}>
                  {onto.data.roles.map(r => <option key={r} value={r}>{r}</option>)}</select></td>
                <td style={td}><select value={cur(c, 'concept') ?? ''} onChange={e => set(c.name, 'concept', e.target.value || null)} style={{ ...input, width: 190 }}>
                  <option value="">– none –</option>
                  {Object.entries(families).map(([f, label]) => <optgroup key={f} label={label}>{onto.data.concepts.filter(k => k.family === f).map(k => <option key={k.id} value={k.id}>{k.en}</option>)}</optgroup>)}</select></td>
                <td style={{ ...td, textAlign: 'center' }}><input type="checkbox" disabled={!modelRole} checked={modelRole && cur(c, 'use_in_model')} onChange={e => set(c.name, 'use_in_model', e.target.checked)} /></td>
                <td style={td}><Confidence v={c.confidence} /></td>
                <td style={{ ...td, fontSize: 12 }}>{SOURCE[c.source] || c.source}</td>
                <td style={{ ...td, fontSize: 12, maxWidth: 380 }}>{c.reason}
                  {c.warnings.map(w => <div key={w} style={{ color: '#8C5A0C', display: 'flex', gap: 4, alignItems: 'center', marginTop: 3 }}><AlertTriangle size={11} />{WARN[w] || w}{c.duplicate_of && (w === 'redundant' || w === 'one_to_one') ? `: ${c.duplicate_of}` : ''}</div>)}</td>
              </tr>);
          })}</tbody>
        </table>
      </Card>
    </div>
  );
}
