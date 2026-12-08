import { useState } from 'react';
import { AlertTriangle, ArrowRight, ChevronDown, ChevronUp, Loader, TrendingDown, TrendingUp, Users } from 'lucide-react';
import { api } from '../api';
import { useModel } from '../ModelContext';
import { PAGE_GUIDE } from '../constants';
import { COLORS, card, h1, sub, riskColor } from '../theme';

export const Card = ({ children, style }) => <div style={{ ...card, ...style }}>{children}</div>;

export const PageHeader = ({ title, subtitle, right }) => (
  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 20, marginBottom: 22 }}>
    <div><h1 style={h1}>{title}</h1>{subtitle && <p style={sub}>{subtitle}</p>}</div>
    {right}
  </div>
);

export const KPICard = ({ icon: Icon, label, value, sub: subText, trend, trendDir, color = 'blue' }) => {
  const cols = { blue: COLORS.blue, green: COLORS.low, red: COLORS.high, amber: COLORS.medium, purple: COLORS.purple };
  return (
    <div style={{ ...card, padding: '18px 20px' }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 7, color: COLORS.slate }}>
        {Icon && <Icon size={15} color={cols[color]} />}
        <span style={{ fontSize: 12.5, fontWeight: 500 }}>{label}</span>
        {trend && <span style={{ marginLeft: 'auto', fontSize: 12, fontWeight: 600, color: trendDir === 'up' ? COLORS.low : COLORS.high, display: 'flex', alignItems: 'center', gap: 2 }}>
          {trendDir === 'up' ? <TrendingUp size={12} /> : <TrendingDown size={12} />}{trend}
        </span>}
      </div>
      <p style={{ fontSize: 30, fontWeight: 680, color: COLORS.ink, margin: '10px 0 4px', fontVariantNumeric: 'tabular-nums', letterSpacing: -0.8, lineHeight: 1.1 }}>{value}</p>
      {subText && <p style={{ fontSize: 12, color: COLORS.slate, margin: 0, lineHeight: 1.45 }}>{subText}</p>}
    </div>
  );
};

const GUIDE_KEY = 'cuvio.guide.collapsed';

/** Sayfanın başındaki yönlendirme: bu sayfa ne işe yarar, burada ne yapılır, sonra nereye gidilir. Kapatılırsa tercih hatırlanır. */
export const PageGuide = ({ page, goTo, available = [] }) => {
  const [collapsed, setCollapsed] = useState(() => { try { return localStorage.getItem(GUIDE_KEY) === '1'; } catch { return false; } });
  const g = PAGE_GUIDE[page];
  if (!g) return null;
  const toggle = () => { const v = !collapsed; setCollapsed(v); try { localStorage.setItem(GUIDE_KEY, v ? '1' : '0'); } catch { /* özel mod */ } };
  const next = g.next && available.includes(g.next.page) ? g.next : null;
  return (
    <div style={{ marginBottom: 20, border: `1px solid ${COLORS.border}`, borderRadius: 8, background: '#FBFAF7' }}>
      <button onClick={toggle} aria-expanded={!collapsed} style={{ width: '100%', display: 'flex', alignItems: 'center', gap: 10, padding: '10px 16px', border: 'none', background: 'none', cursor: 'pointer', textAlign: 'left', fontFamily: 'inherit' }}>
        <span style={{ fontSize: 11, fontWeight: 600, letterSpacing: 0.6, textTransform: 'uppercase', color: COLORS.blue, flexShrink: 0 }}>What to do here</span>
        <span style={{ fontSize: 13, color: '#545C56', flex: 1 }}>{g.purpose}</span>
        {collapsed ? <ChevronDown size={15} color={COLORS.slate} /> : <ChevronUp size={15} color={COLORS.slate} />}
      </button>
      {!collapsed && (
        <div style={{ display: 'flex', alignItems: 'flex-end', gap: 24, padding: '2px 16px 14px' }}>
          <ol style={{ flex: 1, margin: 0, padding: 0, listStyle: 'none', display: 'grid', gridTemplateColumns: `repeat(${g.steps.length},1fr)`, gap: 18 }}>
            {g.steps.map((s, i) => (
              <li key={i} style={{ display: 'flex', gap: 9, fontSize: 12.5, lineHeight: 1.5, color: '#3A423D' }}>
                <span style={{ flexShrink: 0, width: 19, height: 19, borderRadius: 10, border: `1px solid ${COLORS.blue}`, color: COLORS.blue, fontSize: 11, fontWeight: 600, display: 'flex', alignItems: 'center', justifyContent: 'center', marginTop: 1 }}>{i + 1}</span>
                <span>{s}</span>
              </li>))}
          </ol>
          {next && <button onClick={() => goTo(next.page)} style={{ flexShrink: 0, display: 'inline-flex', alignItems: 'center', gap: 5, padding: '6px 12px', border: `1px solid ${COLORS.border}`, borderRadius: 6, background: '#fff', color: COLORS.blue, fontSize: 12, fontWeight: 600, cursor: 'pointer', fontFamily: 'inherit' }}>Next: {next.label}<ArrowRight size={13} /></button>}
        </div>
      )}
    </div>
  );
};

export const RiskBadge = ({ risk }) => {
  const c = { High: { bg: '#F8E1DB', color: '#B23A26' }, Medium: { bg: '#F6EBCB', color: '#A8700F' }, Low: { bg: '#DCEEE3', color: '#2F7650' } }[risk] || { bg: '#F0EEE7', color: '#6F776F' };
  return <span style={{ padding: '3px 10px', borderRadius: 20, fontSize: 11, fontWeight: 600, background: c.bg, color: c.color }}>{risk}</span>;
};

export const PriorityBadge = ({ p }) => {
  const c = { Critical: ['#F8E1DB', '#B23A26'], High: ['#F6EBCB', '#A8700F'], Medium: ['#D3E5EB', '#184E60'], Low: ['#F0EEE7', '#6F776F'] }[p] || ['#F0EEE7', '#6F776F'];
  return <span style={{ padding: '3px 10px', borderRadius: 20, fontSize: 11, fontWeight: 600, background: c[0], color: c[1] }}>{p}</span>;
};

/** Half-circle gauge. The number sits inside the arc, on its base line, where the arc is widest; the caption goes below the arc. */
export const ChurnGauge = ({ value, label = 'Churn probability', level }) => {
  const p = Math.max(0, Math.min(100, value * 100));
  const color = riskColor(level ?? (p >= 60 ? 'High' : p >= 30 ? 'Medium' : 'Low'));
  const arc = 'M 22 112 A 88 88 0 0 1 198 112';
  return (
    <svg viewBox="0 0 220 146" width="220" height="146" role="img" aria-label={`${label} ${p.toFixed(1)}%`} style={{ display: 'block', margin: '0 auto' }}>
      <path d={arc} fill="none" stroke="#ECEAE3" strokeWidth="12" strokeLinecap="round" />
      {p > 0 && <path d={arc} pathLength="100" fill="none" stroke={color} strokeWidth="12" strokeLinecap="round"
        strokeDasharray={`${p} 100`} style={{ transition: 'stroke-dasharray .8s ease, stroke .3s ease' }} />}
      <text x="110" y="106" textAnchor="middle" style={{ fontSize: 36, fontWeight: 700, fill: COLORS.ink, letterSpacing: -1, fontVariantNumeric: 'tabular-nums' }}>{p.toFixed(1)}%</text>
      <text x="22" y="136" textAnchor="middle" style={{ fontSize: 10.5, fill: '#9AA19A' }}>0</text>
      <text x="110" y="136" textAnchor="middle" style={{ fontSize: 12, fontWeight: 500, fill: COLORS.slate }}>{label}</text>
      <text x="198" y="136" textAnchor="middle" style={{ fontSize: 10.5, fill: '#9AA19A' }}>100</text>
    </svg>
  );
};

/** Yatay SHAP çubukları. items: [{display, shap}] (işaretli değer). */
export const ShapBars = ({ items, valueKey = 'shap', max }) => {
  const m = max ?? Math.max(...items.map(d => Math.abs(d[valueKey])), 1e-9);
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
      {items.map((d, i) => {
        const v = d[valueKey];
        const pos = d.direction ? d.direction === 'increases_churn' : v > 0;
        return (
          <div key={i} style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
            <span style={{ width: 170, fontSize: 12, color: '#545C56', textAlign: 'right', flexShrink: 0 }} title={d.feature}>{d.display}</span>
            <div style={{ flex: 1, height: 20, background: '#F0EEE7', borderRadius: 4, overflow: 'hidden' }}>
              <div style={{ width: `${(Math.abs(v) / m) * 100}%`, height: '100%', background: pos ? COLORS.high : COLORS.blue, borderRadius: 4, transition: 'width .6s' }} />
            </div>
            <span style={{ width: 56, fontSize: 12, fontWeight: 600, color: pos ? COLORS.high : COLORS.blue }}>{v > 0 ? '+' : ''}{(v * 100).toFixed(1)}%</span>
          </div>
        );
      })}
    </div>
  );
};

export const Legend = () => (
  <div style={{ display: 'flex', gap: 16, marginTop: 14, paddingTop: 12, borderTop: '1px solid #F0EEE7' }}>
    <span style={{ display: 'flex', alignItems: 'center', gap: 4, fontSize: 11, color: COLORS.slate }}><i style={{ width: 12, height: 12, borderRadius: 2, background: COLORS.high, display: 'inline-block' }} />Increases churn</span>
    <span style={{ display: 'flex', alignItems: 'center', gap: 4, fontSize: 11, color: COLORS.slate }}><i style={{ width: 12, height: 12, borderRadius: 2, background: COLORS.blue, display: 'inline-block' }} />Decreases churn</span>
  </div>
);

export const Loading = ({ text = 'Loading…' }) => (
  <div style={{ display: 'flex', alignItems: 'center', gap: 8, color: COLORS.slate, fontSize: 13, padding: 24 }}><Loader size={16} className="spin" />{text}</div>
);

export const ErrorBox = ({ error }) => (
  <div style={{ background: '#FBEFEB', border: '1px solid #EFC4BA', borderRadius: 10, padding: 16, color: '#7F2A1B', fontSize: 13, display: 'flex', gap: 8, alignItems: 'center' }}>
    <AlertTriangle size={16} /> {String(error)}
  </div>
);

export const Tabs = ({ options, value, onChange, colorOf }) => (
  <div style={{ display: 'inline-flex', gap: 2, flexWrap: 'wrap', padding: 3, background: '#EFEDE6', borderRadius: 9 }}>
    {options.map(o => {
      const active = value === o; const c = colorOf ? colorOf(o) : COLORS.blue;
      return <button key={o} onClick={() => onChange(o)} aria-pressed={active} style={{ padding: '6px 13px', borderRadius: 7, border: 'none', background: active ? '#fff' : 'transparent', boxShadow: active ? '0 1px 2px rgba(31,36,33,.14)' : 'none', fontSize: 12.5, fontWeight: 600, color: active ? c : COLORS.slate, cursor: 'pointer' }}>{o}</button>;
    })}
  </div>
);

/** Which customers the action pages are showing: the stayers of the training table, or the list uploaded on "Score a list". */
export const PopulationBar = ({ goTo }) => {
  const { health, refresh } = useModel();
  const [busy, setBusy] = useState(false);
  const pop = health?.population;
  if (!pop) return null;
  const uploaded = pop.source === 'uploaded';
  const reset = async () => { setBusy(true); try { await api.resetPopulation(); await refresh(); } finally { setBusy(false); } };
  const link = { border: 'none', background: 'none', padding: 0, color: COLORS.blue, fontSize: 12.5, fontWeight: 600, cursor: 'pointer' };
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 12, flexWrap: 'wrap', marginBottom: 18, padding: '10px 16px', borderRadius: 10, background: uploaded ? '#EEF5F7' : '#FBFAF7', border: `1px solid ${uploaded ? '#C9DEE5' : COLORS.border}`, fontSize: 13, color: '#3A423D' }}>
      <Users size={16} color={COLORS.blue} style={{ flexShrink: 0 }} />
      <span style={{ flex: 1, minWidth: 260, lineHeight: 1.5 }}>
        Showing <strong>{pop.customers.toLocaleString('en-US')} current customers</strong>
        {uploaded ? <> from <strong>{pop.filename || 'the uploaded list'}</strong> · scored {pop.created_at?.replace('T', ' ').slice(0, 16)}</>
          : <> from the training table · the {pop.history.churned.toLocaleString('en-US')} customers who already left are not counted</>}
      </span>
      {goTo && <button style={link} onClick={() => goTo('batch')}>{uploaded ? 'Upload a newer list' : 'Upload a current list'}</button>}
      {uploaded && <button style={{ ...link, color: COLORS.slate }} disabled={busy} onClick={reset}>{busy ? 'Switching…' : 'Back to training table'}</button>}
    </div>
  );
};
