// Cuvio mark: an open ring (the letter C, and the loop a customer stays in) closed by one dot, the customer who was kept.
import { COLORS } from '../theme';

export function LogoMark({ size = 32 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" role="img" aria-label="Cuvio">
      <defs>
        <linearGradient id="cuvio-mark" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#2A7A92" /><stop offset="1" stopColor="#164A5B" />
        </linearGradient>
      </defs>
      <rect width="32" height="32" rx="8" fill="url(#cuvio-mark)" />
      <path d="M21.5 10.5 A7.8 7.8 0 1 0 21.5 21.5" fill="none" stroke="#fff" strokeWidth="3.2" strokeLinecap="round" />
      <circle cx="23.2" cy="16" r="2.5" fill="#F2B84B" />
    </svg>
  );
}

export default function Logo() {
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 11 }}>
      <LogoMark size={34} />
      <div style={{ lineHeight: 1.15 }}>
        <div style={{ fontSize: 18, fontWeight: 700, letterSpacing: -0.4, color: COLORS.ink }}>Cuvio</div>
        <div style={{ fontSize: 10.5, fontWeight: 600, letterSpacing: 0.9, textTransform: 'uppercase', color: '#8A9189' }}>Retention Intelligence</div>
      </div>
    </div>
  );
}
