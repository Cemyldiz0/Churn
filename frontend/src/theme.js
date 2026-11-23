// Ortak renkler ve stil parçaları. Tüm sayfalar aynı dili konuşsun diye tek yerde.
export const COLORS = {
  high: '#EF4444', medium: '#F59E0B', low: '#10B981',
  blue: '#3B82F6', purple: '#8B5CF6', slate: '#64748B', ink: '#0F172A', border: '#E2E8F0',
};

export const SEGMENT_COLORS = {
  VIP: '#8B5CF6', Platinum: '#3B82F6', Gold: '#F59E0B', Silver: '#64748B',
  Basic: '#F97316', 'Costly Customer': '#EF4444', Unknown: '#94A3B8',
};

export const CLUSTER_COLORS = { 'At-Risk': '#EF4444', Watch: '#F59E0B', Stable: '#3B82F6', Loyal: '#10B981' };

export const card = { background: '#fff', borderRadius: 12, padding: 24, border: `1px solid ${COLORS.border}` };
export const h1 = { fontSize: 24, fontWeight: 700, color: COLORS.ink, margin: 0 };
export const sub = { fontSize: 14, color: COLORS.slate, margin: '4px 0 0' };
export const h3 = { fontSize: 15, fontWeight: 600, color: COLORS.ink, margin: '0 0 16px' };
export const th = { padding: '10px 14px', textAlign: 'left', fontWeight: 600, color: '#475569', fontSize: 11, textTransform: 'uppercase', letterSpacing: 0.5, borderBottom: `1px solid ${COLORS.border}` };
export const td = { padding: '10px 14px', color: '#475569', fontSize: 13 };
export const input = { padding: '8px 12px', borderRadius: 8, border: '1px solid #CBD5E1', fontSize: 13, background: '#fff', width: '100%', color: '#334155', boxSizing: 'border-box' };
export const label = { fontSize: 12, fontWeight: 600, color: '#475569', marginBottom: 4, display: 'block' };
export const btnPrimary = { padding: '10px 18px', background: COLORS.blue, color: '#fff', border: 'none', borderRadius: 8, fontSize: 13, fontWeight: 600, cursor: 'pointer', display: 'inline-flex', alignItems: 'center', gap: 6 };
export const btnGhost = { padding: '8px 16px', background: '#F1F5F9', border: `1px solid ${COLORS.border}`, borderRadius: 8, fontSize: 12, fontWeight: 600, color: '#475569', cursor: 'pointer', display: 'inline-flex', alignItems: 'center', gap: 4 };

export const pct = (x, d = 1) => `${(x * 100).toFixed(d)}%`;
export const num = (x, d = 0) => Number(x).toLocaleString(undefined, { maximumFractionDigits: d });
export const riskColor = (level) => ({ High: COLORS.high, Medium: COLORS.medium, Low: COLORS.low }[level] || COLORS.slate);
