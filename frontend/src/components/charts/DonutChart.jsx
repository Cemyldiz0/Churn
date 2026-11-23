// Halka grafik. visx Pie.
import { Group } from '@visx/group';
import { Pie } from '@visx/shape';
import ChartFrame, { Legend } from './ChartFrame';
import { COLORS, num } from '../../theme';

/** data: [{ label, value, color }] */
export default function DonutChart({ data, height = 200, centerLabel }) {
  const total = data.reduce((s, d) => s + d.value, 0);
  return (
    <>
      <ChartFrame height={height}>{({ width }) => {
        const r = Math.min(width, height) / 2 - 6;
        return (
          <svg width={width} height={height}>
            <Group left={width / 2} top={height / 2}>
              <Pie data={data} pieValue={d => d.value} outerRadius={r} innerRadius={r * 0.66} padAngle={0.03} cornerRadius={3}>
                {pie => pie.arcs.map((arc, i) => <path key={i} d={pie.path(arc)} fill={arc.data.color} />)}
              </Pie>
              <text textAnchor="middle" dy={-2} style={{ fontSize: 18, fontWeight: 700, fill: COLORS.ink }}>{num(total)}</text>
              <text textAnchor="middle" dy={14} style={{ fontSize: 10, fill: COLORS.slate }}>{centerLabel}</text>
            </Group>
          </svg>
        );
      }}</ChartFrame>
      <Legend items={data.map(d => ({ label: d.label, color: d.color, extra: num(d.value) }))} />
    </>
  );
}
