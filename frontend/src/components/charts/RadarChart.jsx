// Radar (örümcek ağı) grafiği. Noktalar kutupsal koordinattan hesaplanır, visx LinePath ile çizilir.
import { curveLinearClosed } from '@visx/curve';
import { Group } from '@visx/group';
import { scaleLinear } from '@visx/scale';
import { Line, LinePath } from '@visx/shape';
import { Text } from '@visx/text';
import ChartFrame, { Legend } from './ChartFrame';

/** axes: ['Spending', ...]; series: [{ label, color, values: [0..100 per axis] }] */
export default function RadarChart({ axes, series, height = 300, levels = 4 }) {
  return (
    <>
      <ChartFrame height={height}>{({ width }) => {
        const cx = width / 2, cy = height / 2, r = Math.min(width, height) / 2 - 34;
        const angle = i => (Math.PI * 2 * i) / axes.length - Math.PI / 2;
        const rad = scaleLinear({ domain: [0, 100], range: [0, r] });
        const pt = (i, v) => ({ x: Math.cos(angle(i)) * rad(v), y: Math.sin(angle(i)) * rad(v) });
        return (
          <svg width={width} height={height}>
            <Group left={cx} top={cy}>
              {Array.from({ length: levels }, (_, l) => {
                const v = ((l + 1) / levels) * 100;
                const pts = axes.map((_, i) => pt(i, v));
                return <LinePath key={l} data={pts} x={d => d.x} y={d => d.y} curve={curveLinearClosed} stroke="#E3E1D9" fill="none" />;
              })}
              {axes.map((a, i) => {
                const end = pt(i, 100), lab = pt(i, 118);
                return (
                  <Group key={a}>
                    <Line from={{ x: 0, y: 0 }} to={end} stroke="#E3E1D9" />
                    <Text x={lab.x} y={lab.y} textAnchor="middle" verticalAnchor="middle" style={{ fontSize: 11, fill: '#545C56' }}>{a}</Text>
                  </Group>
                );
              })}
              {series.map(s => {
                const pts = s.values.map((v, i) => pt(i, v));
                return <LinePath key={s.label} data={pts} x={d => d.x} y={d => d.y} curve={curveLinearClosed} stroke={s.color} strokeWidth={2} fill={s.color} fillOpacity={0.12} />;
              })}
            </Group>
          </svg>
        );
      }}</ChartFrame>
      <Legend items={series.map(s => ({ label: s.label, color: s.color }))} />
    </>
  );
}
