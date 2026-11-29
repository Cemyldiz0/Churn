// Ortak grafik iskeleti: ParentSize ile genişlik, sabit yükseklik, kenar boşlukları, tooltip stili.
import { ParentSize } from '@visx/responsive';
import { COLORS } from '../../theme';

export const DEFAULT_MARGIN = { top: 12, right: 16, bottom: 36, left: 48 };

export const axisStyle = {
  stroke: '#CFD3CB', tickStroke: '#CFD3CB',
  tickLabelProps: () => ({ fill: '#9AA19A', fontSize: 10, fontFamily: 'inherit', textAnchor: 'middle' }),
};
export const leftAxisStyle = { ...axisStyle, tickLabelProps: () => ({ fill: '#9AA19A', fontSize: 10, fontFamily: 'inherit', textAnchor: 'end', dx: -4, dy: 3 }) };
export const gridStyle = { stroke: '#F0EEE7', strokeDasharray: '3 3' };

export const tooltipStyles = {
  position: 'absolute', pointerEvents: 'none', background: '#fff', border: `1px solid ${COLORS.border}`, borderRadius: 8,
  padding: '6px 10px', fontSize: 12, color: '#3A423D', boxShadow: '0 4px 12px rgba(15,23,42,.08)', zIndex: 10, whiteSpace: 'nowrap',
};

/** children({ width, height }) ile çizim; genişlik konteynerden gelir. */
export default function ChartFrame({ height = 240, children }) {
  return (
    <div style={{ width: '100%', height, position: 'relative' }}>
      <ParentSize debounceTime={50}>{({ width }) => (width > 10 ? children({ width, height }) : null)}</ParentSize>
    </div>
  );
}

export const Legend = ({ items }) => (
  <div style={{ display: 'flex', gap: 14, flexWrap: 'wrap', justifyContent: 'center', marginTop: 6 }}>
    {items.map(it => (
      <span key={it.label} style={{ display: 'inline-flex', alignItems: 'center', gap: 5, fontSize: 11, color: COLORS.slate }}>
        <i style={{ width: 10, height: 10, borderRadius: it.dashed ? 0 : 5, background: it.color, display: 'inline-block', borderTop: it.dashed ? `2px dashed ${it.color}` : 'none', height: it.dashed ? 0 : 10 }} />{it.label}{it.extra ? `: ${it.extra}` : ''}
      </span>
    ))}
  </div>
);
