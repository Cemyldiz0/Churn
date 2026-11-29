// Kolon Analizi kartlarının grafikleri. Tip backend'den gelir (rolüne göre): category | ordinal | numeric | cohort | target.
// Tek eksen kuralı: çubuk yüksekliği HER ZAMAN churn oranıdır; müşteri sayısı ikinci eksen değil, tooltip ve alt yazıdır.
import { useState } from 'react';
import { COLORS, num, pct } from '../theme';

const W = 320, INK = '#545C56', MUTED = '#9AA19A', GRID = '#EEECE4';
const CHURN = COLORS.high, STAY = COLORS.blue;      // doğrulandı: renk körlüğü ayrımı ΔE 26.7 (validate_palette)

const Tip = ({ tip }) => tip && (
  <div style={{ position: 'absolute', left: Math.min(tip.x, W - 150), top: 0, pointerEvents: 'none', background: '#fff', border: `1px solid ${COLORS.border}`,
    borderRadius: 8, padding: '6px 10px', fontSize: 11, color: '#3A423D', boxShadow: '0 4px 12px rgba(15,23,42,.1)', zIndex: 5, whiteSpace: 'nowrap' }}>
    <strong>{tip.title}</strong>{tip.rows.map(([k, v]) => <div key={k}><span style={{ color: MUTED }}>{k}: </span>{v}</div>)}
  </div>
);

const short = (s, n = 11) => (String(s).length > n ? String(s).slice(0, n - 1) + '…' : String(s));

/** Kategori / seviye başına churn oranı. Taban oran kesik çizgiyle; çubuk tabana göre renklenmez, tek seri tek renk. */
function RateBars({ bars, baseRate, withRate = true }) {
  const [tip, setTip] = useState(null);
  const H = 150, m = { t: 14, r: 6, b: 34, l: 30 };
  const iw = W - m.l - m.r, ih = H - m.t - m.b;
  const total = bars.reduce((a, b) => a + b.count, 0);
  const val = b => (withRate ? b.rate : b.count / total);
  const max = Math.min(1, Math.max(...bars.map(val), withRate ? baseRate : 0, 0.01) * 1.12);   // oran %100'ü geçemez
  const bw = iw / bars.length;
  const y = v => m.t + ih - (v / max) * ih;
  return (
    <div style={{ position: 'relative' }}>
      <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label="Churn rate per category">
        {[0, 0.5, 1].map(f => <g key={f}><line x1={m.l} x2={W - m.r} y1={y(max * f)} y2={y(max * f)} stroke={GRID} />
          <text x={m.l - 4} y={y(max * f) + 3} fontSize="9" fill={MUTED} textAnchor="end">{pct(max * f, 0)}</text></g>)}
        {bars.map((b, i) => {
          const h = Math.max(1, (val(b) / max) * ih);
          return (
            <g key={i} onMouseEnter={() => setTip({ x: m.l + i * bw, title: b.label, rows: [...(withRate ? [['Churn rate', pct(b.rate)]] : []), ['Customers', `${num(b.count)} (${pct(b.count / total, 0)})`]] })} onMouseLeave={() => setTip(null)}>
              <rect x={m.l + i * bw} y={m.t} width={bw} height={ih + 4} fill="transparent" />
              <rect x={m.l + i * bw + 1} y={y(val(b))} width={Math.max(2, bw - 2)} height={h} rx={Math.min(4, bw / 3)} fill={withRate ? CHURN : COLORS.slate} opacity={tip?.title === b.label ? 1 : 0.85} />
              {bars.length <= 12 && <text x={m.l + i * bw + bw / 2} y={H - 20} fontSize="9" fill={INK} textAnchor="middle">{short(b.label, Math.max(4, Math.floor(bw / 5.5)))}</text>}
              {bars.length <= 8 && <text x={m.l + i * bw + bw / 2} y={H - 9} fontSize="8" fill={MUTED} textAnchor="middle">n={num(b.count)}</text>}
            </g>
          );
        })}
        {withRate && <g><line x1={m.l} x2={W - m.r} y1={y(baseRate)} y2={y(baseRate)} stroke={INK} strokeDasharray="4 3" strokeWidth="1" />
          <text x={W - m.r} y={y(baseRate) - 3} fontSize="9" fill={INK} textAnchor="end">overall {pct(baseRate, 0)}</text></g>}
      </svg>
      <Tip tip={tip} />
    </div>
  );
}

/** Sayısal kolon: churn eden / kalan dağılımı (üst) + 10'luk dilimlerde churn oranı (alt). İki ayrı grafik, iki ayrı eksen. */
function Numeric({ data, baseRate }) {
  const [tip, setTip] = useState(null);
  const H = 96, m = { t: 6, r: 6, b: 16, l: 30 };
  const iw = W - m.l - m.r, ih = H - m.t - m.b;
  const hist = data.histogram;
  const tot = { c: hist.reduce((a, h) => a + h.churned, 0) || 1, r: hist.reduce((a, h) => a + h.retained, 0) || 1 };
  const dens = hist.map(h => ({ ...h, c: h.churned / tot.c, r: h.retained / tot.r }));   // sınıf içi pay: sınıf büyüklükleri farklı olsa da şekiller kıyaslanır
  const max = Math.max(...dens.flatMap(d => [d.c, d.r]), 0.001);
  const bw = iw / dens.length;
  const fmt = v => (Math.abs(v) >= 100 ? v.toFixed(0) : v.toFixed(2));
  return (
    <div style={{ position: 'relative' }}>
      <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label="Distribution for churned and retained customers">
        <line x1={m.l} x2={W - m.r} y1={m.t + ih} y2={m.t + ih} stroke="#CFD3CB" />
        {dens.map((d, i) => (
          <g key={i} onMouseEnter={() => setTip({ x: m.l + i * bw, title: `${fmt(d.x0)} – ${fmt(d.x1)}`, rows: [['Churned', `${num(d.churned)} (${pct(d.c)})`], ['Retained', `${num(d.retained)} (${pct(d.r)})`]] })} onMouseLeave={() => setTip(null)}>
            <rect x={m.l + i * bw} y={m.t} width={bw} height={ih} fill="transparent" />
            <rect x={m.l + i * bw + 1} y={m.t + ih - (d.r / max) * ih} width={Math.max(1, bw / 2 - 1)} height={(d.r / max) * ih} fill={STAY} rx="1.5" />
            <rect x={m.l + i * bw + bw / 2} y={m.t + ih - (d.c / max) * ih} width={Math.max(1, bw / 2 - 1)} height={(d.c / max) * ih} fill={CHURN} rx="1.5" />
          </g>
        ))}
        <text x={m.l} y={H - 4} fontSize="9" fill={MUTED}>{fmt(hist[0].x0)}</text>
        <text x={W - m.r} y={H - 4} fontSize="9" fill={MUTED} textAnchor="end">{fmt(hist[hist.length - 1].x1)}</text>
      </svg>
      <Tip tip={tip} />
      <div style={{ display: 'flex', gap: 12, justifyContent: 'center', fontSize: 10, color: INK, margin: '0 0 6px' }}>
        <span><i style={{ display: 'inline-block', width: 8, height: 8, borderRadius: 2, background: STAY, marginRight: 4 }} />Retained (mean {fmt(data.mean_retained)})</span>
        <span><i style={{ display: 'inline-block', width: 8, height: 8, borderRadius: 2, background: CHURN, marginRight: 4 }} />Churned (mean {fmt(data.mean_churned)})</span>
      </div>
      <div style={{ fontSize: 10, color: MUTED, margin: '2px 0 0' }}>Churn rate by decile (low → high)</div>
      <RateBars bars={data.deciles.map((d, i) => ({ ...d, label: d.label, short: `D${i + 1}` }))} baseRate={baseRate} />
    </div>
  );
}

/** Tarih kolonu: aylık kohortun churn oranı (çizgi). */
function Cohort({ data, baseRate }) {
  const [tip, setTip] = useState(null);
  const pts = data.points;
  const H = 150, m = { t: 12, r: 8, b: 22, l: 30 };
  const iw = W - m.l - m.r, ih = H - m.t - m.b;
  const lo = Math.min(...pts.map(p => p.rate), baseRate) * 0.9, hi = Math.max(...pts.map(p => p.rate), baseRate) * 1.08 || 1;
  const x = i => m.l + (pts.length === 1 ? iw / 2 : (i / (pts.length - 1)) * iw), y = v => m.t + ih - ((v - lo) / (hi - lo || 1)) * ih;
  return (
    <div style={{ position: 'relative' }}>
      <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label="Churn rate by signup month">
        {[lo, (lo + hi) / 2, hi].map((v, i) => <g key={i}><line x1={m.l} x2={W - m.r} y1={y(v)} y2={y(v)} stroke={GRID} /><text x={m.l - 4} y={y(v) + 3} fontSize="9" fill={MUTED} textAnchor="end">{pct(v, 0)}</text></g>)}
        <line x1={m.l} x2={W - m.r} y1={y(baseRate)} y2={y(baseRate)} stroke={INK} strokeDasharray="4 3" />
        <polyline fill="none" stroke={CHURN} strokeWidth="2" strokeLinejoin="round" points={pts.map((p, i) => `${x(i)},${y(p.rate)}`).join(' ')} />
        {pts.map((p, i) => <g key={i} onMouseEnter={() => setTip({ x: x(i), title: p.month, rows: [['Churn rate', pct(p.rate)], ['Customers', num(p.count)]] })} onMouseLeave={() => setTip(null)}>
          <rect x={x(i) - iw / pts.length / 2} y={m.t} width={iw / pts.length} height={ih} fill="transparent" />
          {(tip?.title === p.month || pts.length <= 3) && <circle cx={x(i)} cy={y(p.rate)} r="4" fill={CHURN} stroke="#fff" strokeWidth="2" />}</g>)}
        <text x={m.l} y={H - 6} fontSize="9" fill={MUTED}>{pts[0].month}</text>
        <text x={W - m.r} y={H - 6} fontSize="9" fill={MUTED} textAnchor="end">{pts[pts.length - 1].month}</text>
      </svg>
      <Tip tip={tip} />
    </div>
  );
}

export default function ColumnChart({ chart, baseRate }) {
  const d = chart.data;
  if (chart.chart === 'none' || !d) return null;
  if (chart.chart === 'numeric') return <Numeric data={d} baseRate={baseRate} />;
  if (chart.chart === 'cohort') return <Cohort data={d} baseRate={baseRate} />;
  if (chart.chart === 'target') return <RateBars bars={d.bars} baseRate={baseRate} withRate={false} />;
  return (<>
    <RateBars bars={d.bars} baseRate={baseRate} />
    {d.truncated && <div style={{ fontSize: 10, color: MUTED }}>Top 15 of {d.n_categories} categories; the rest grouped as “Diğer”.</div>}
  </>);
}
