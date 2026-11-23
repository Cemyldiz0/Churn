import { TrendingDown, TrendingUp, AlertTriangle, Loader } from 'lucide-react';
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
    <div style={{ ...card, padding: '20px 24px', position: 'relative', overflow: 'hidden' }}>
      <div style={{ position: 'absolute', top: 0, left: 0, width: 4, height: '100%', background: cols[color] }} />
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
        <div>
          <p style={{ fontSize: 12, color: COLORS.slate, fontWeight: 600, textTransform: 'uppercase', letterSpacing: 0.5, margin: 0 }}>{label}</p>
          <p style={{ fontSize: 28, fontWeight: 700, color: COLORS.ink, margin: '6px 0 2px' }}>{value}</p>
          {subText && <p style={{ fontSize: 12, color: '#94A3B8', margin: 0 }}>{subText}</p>}
        </div>
        <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'flex-end', gap: 8 }}>
          <div style={{ width: 40, height: 40, borderRadius: 10, background: `${cols[color]}15`, display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
            {Icon && <Icon size={20} color={cols[color]} />}
          </div>
          {trend && <span style={{ fontSize: 12, fontWeight: 600, color: trendDir === 'up' ? COLORS.low : COLORS.high, display: 'flex', alignItems: 'center', gap: 2 }}>
            {trendDir === 'up' ? <TrendingUp size={12} /> : <TrendingDown size={12} />}{trend}
          </span>}
        </div>
      </div>
    </div>
  );
};

export const RiskBadge = ({ risk }) => {
  const c = { High: { bg: '#FEE2E2', color: '#DC2626' }, Medium: { bg: '#FEF3C7', color: '#D97706' }, Low: { bg: '#D1FAE5', color: '#059669' } }[risk] || { bg: '#F1F5F9', color: '#64748B' };
  return <span style={{ padding: '3px 10px', borderRadius: 20, fontSize: 11, fontWeight: 600, background: c.bg, color: c.color }}>{risk}</span>;
};

export const PriorityBadge = ({ p }) => {
  const c = { Critical: ['#FEE2E2', '#DC2626'], High: ['#FEF3C7', '#D97706'], Medium: ['#DBEAFE', '#2563EB'], Low: ['#F1F5F9', '#64748B'] }[p] || ['#F1F5F9', '#64748B'];
  return <span style={{ padding: '3px 10px', borderRadius: 20, fontSize: 11, fontWeight: 600, background: c[0], color: c[1] }}>{p}</span>;
};

export const ChurnGauge = ({ value, label = 'Churn Probability' }) => {
  const p = value * 100;
  const color = riskColor(p >= 60 ? 'High' : p >= 30 ? 'Medium' : 'Low');
  const circ = 2 * Math.PI * 70;
  const offset = circ - (p / 100) * circ * 0.75;
  return (
    <div style={{ position: 'relative', width: 200, height: 160, margin: '0 auto' }}>
      <svg viewBox="0 0 200 160" style={{ width: 200, height: 160 }}>
        <path d="M 30 140 A 70 70 0 1 1 170 140" fill="none" stroke="#E2E8F0" strokeWidth="14" strokeLinecap="round" />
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
            <span style={{ width: 170, fontSize: 12, color: '#475569', textAlign: 'right', flexShrink: 0 }} title={d.feature}>{d.display}</span>
            <div style={{ flex: 1, height: 20, background: '#F1F5F9', borderRadius: 4, overflow: 'hidden' }}>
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
  <div style={{ display: 'flex', gap: 16, marginTop: 14, paddingTop: 12, borderTop: '1px solid #F1F5F9' }}>
    <span style={{ display: 'flex', alignItems: 'center', gap: 4, fontSize: 11, color: COLORS.slate }}><i style={{ width: 12, height: 12, borderRadius: 2, background: COLORS.high, display: 'inline-block' }} />Increases churn</span>
    <span style={{ display: 'flex', alignItems: 'center', gap: 4, fontSize: 11, color: COLORS.slate }}><i style={{ width: 12, height: 12, borderRadius: 2, background: COLORS.blue, display: 'inline-block' }} />Decreases churn</span>
  </div>
);

export const Loading = ({ text = 'Loading…' }) => (
  <div style={{ display: 'flex', alignItems: 'center', gap: 8, color: COLORS.slate, fontSize: 13, padding: 24 }}><Loader size={16} className="spin" />{text}</div>
);

export const ErrorBox = ({ error }) => (
  <div style={{ background: '#FEF2F2', border: '1px solid #FECACA', borderRadius: 10, padding: 16, color: '#991B1B', fontSize: 13, display: 'flex', gap: 8, alignItems: 'center' }}>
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
