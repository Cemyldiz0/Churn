// Ortak renkler ve stil parçaları. Tüm sayfalar aynı dili konuşsun diye tek yerde.
import { DEFAULT_RISK_BANDS } from './constants';

export const COLORS = {
  high: '#C8442F', medium: '#C98A1B', low: '#3E8E63',
  blue: '#1E5F74', purple: '#8A5A83', slate: '#6F776F', ink: '#1F2421', border: '#E3E1D9',
};

// Uygulama kabuğu (kenar çubuğu + sayfa zemini)
export const SHELL = {
  font: "'Segoe UI Variable Text','Segoe UI',system-ui,-apple-system,'Helvetica Neue',Arial,sans-serif",
  pageBg: '#F4F2EC', sidebarBg: '#FBFAF7', text: '#3A423D', muted: '#8A9189', activeBg: '#E8F1F4', hoverBg: '#F0EEE7',
};

export const card = { background: '#fff', borderRadius: 8, padding: 24, border: `1px solid ${COLORS.border}` };
export const h1 = { fontSize: 22, fontWeight: 650, color: COLORS.ink, margin: 0, letterSpacing: -0.2 };
export const sub = { fontSize: 13.5, color: COLORS.slate, margin: '4px 0 0' };
export const h3 = { fontSize: 15, fontWeight: 600, color: COLORS.ink, margin: '0 0 16px' };
export const th = { padding: '10px 14px', textAlign: 'left', fontWeight: 600, color: '#545C56', fontSize: 11, textTransform: 'uppercase', letterSpacing: 0.5, borderBottom: `1px solid ${COLORS.border}` };
export const td = { padding: '10px 14px', color: '#545C56', fontSize: 13 };
export const input = { padding: '8px 12px', borderRadius: 8, border: '1px solid #CFD3CB', fontSize: 13, background: '#fff', width: '100%', color: '#3A423D', boxSizing: 'border-box' };
export const label = { fontSize: 12, fontWeight: 600, color: '#545C56', marginBottom: 4, display: 'block' };
export const btnPrimary = { padding: '10px 18px', background: COLORS.blue, color: '#fff', border: 'none', borderRadius: 6, fontSize: 13, fontWeight: 600, cursor: 'pointer', display: 'inline-flex', alignItems: 'center', gap: 6, fontFamily: 'inherit' };
export const btnGhost = { padding: '8px 16px', background: '#F0EEE7', border: `1px solid ${COLORS.border}`, borderRadius: 6, fontSize: 12, fontWeight: 600, color: '#545C56', cursor: 'pointer', display: 'inline-flex', alignItems: 'center', gap: 4, fontFamily: 'inherit' };

export const pct = (x, d = 1) => `${(x * 100).toFixed(d)}%`;
export const num = (x, d = 0) => Number(x).toLocaleString(undefined, { maximumFractionDigits: d });
export const riskColor = (level) => ({ High: COLORS.high, Medium: COLORS.medium, Low: COLORS.low }[level] || COLORS.slate);
export const riskLevel = (p, bands) => { const b = bands || DEFAULT_RISK_BANDS; return p >= b.high ? 'High' : p >= b.medium ? 'Medium' : 'Low'; };
