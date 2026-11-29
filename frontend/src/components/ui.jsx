import { useState } from 'react';
import { AlertTriangle, ArrowRight, ChevronDown, ChevronUp, Loader, TrendingDown, TrendingUp } from 'lucide-react';
import { PAGE_GUIDE } from '../constants';
import { COLORS, card, h1, sub, riskColor } from '../theme';

export const Card = ({ children, style }) => <div style={{ ...card, ...style }}>{children}</div>;

export const PageHeader = ({ title, subtitle, right }) => (
  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: 24 }}>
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
      <p style={{ fontSize: 28, fontWeight: 650, color: COLORS.ink, margin: '8px 0 2px', fontVariantNumeric: 'tabular-nums', letterSpacing: -0.4 }}>{value}</p>
      {subText && <p style={{ fontSize: 12, color: COLORS.slate, margin: 0 }}>{subText}</p>}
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

export const ChurnGauge = ({ value, label = 'Churn probability', level }) => {
  const p = value * 100;
  const color = riskColor(level ?? (p >= 60 ? 'High' : p >= 30 ? 'Medium' : 'Low'));
  const circ = 2 * Math.PI * 70;
  const offset = circ - (p / 100) * circ * 0.75;
  return (
    <div style={{ position: 'relative', width: 200, height: 160, margin: '0 auto' }}>
      <svg viewBox="0 0 200 160" style={{ width: 200, height: 160 }}>
        <path d="M 30 140 A 70 70 0 1 1 170 140" fill="none" stroke="#E3E1D9" strokeWidth="14" strokeLinecap="round" />
        <path d="M 30 140 A 70 70 0 1 1 170 140" fill="none" stroke={color} strokeWidth="14" strokeLinecap="round"
          strokeDasharray={circ * 0.75} strokeDashoffset={offset} style={{ transition: 'stroke-dashoffset 1s ease' }} />
      </svg>
      <div style={{ position: 'absolute', bottom: 20, left: '50%', transform: 'translateX(-50%)', textAlign: 'center' }}>
        <div style={{ fontSize: 36, fontWeight: 800, color }}>{p.toFixed(1)}%</div>
        <div style={{ fontSize: 12, color: COLORS.slate, fontWeight: 500 }}>{label}</div>
      </div>
    </div>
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
  <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
    {options.map(o => {
      const active = value === o; const c = colorOf ? colorOf(o) : COLORS.blue;
      return <button key={o} onClick={() => onChange(o)} style={{ padding: '6px 14px', borderRadius: 6, border: active ? `2px solid ${c}` : `1px solid ${COLORS.border}`, background: active ? `${c}15` : '#fff', fontSize: 12, fontWeight: 600, color: active ? c : COLORS.slate, cursor: 'pointer' }}>{o}</button>;
    })}
  </div>
);
