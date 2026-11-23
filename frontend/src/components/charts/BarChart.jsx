// Yatay ve dikey çubuk grafikler. visx Bar + scaleBand/scaleLinear.
import { AxisBottom, AxisLeft } from '@visx/axis';
import { GridColumns, GridRows } from '@visx/grid';
import { Group } from '@visx/group';
import { scaleBand, scaleLinear } from '@visx/scale';
import { Bar } from '@visx/shape';
import { Text } from '@visx/text';
import ChartFrame, { axisStyle, gridStyle, leftAxisStyle } from './ChartFrame';
import { COLORS } from '../../theme';

/** data: [{ label, value, color }] – yatay; uzun etiketler için labelWidth. */
export function HBarChart({ data, height, labelWidth = 170, valueFormat = v => v.toFixed(3), domainMax }) {
  const h = height || Math.max(120, data.length * 26 + 30);
  const m = { top: 6, right: 48, bottom: 24, left: labelWidth };
  return (
    <ChartFrame height={h}>{({ width }) => {
      const iw = width - m.left - m.right, ih = h - m.top - m.bottom;
      const y = scaleBand({ domain: data.map(d => d.label), range: [0, ih], padding: 0.25 });
      const x = scaleLinear({ domain: [0, domainMax ?? Math.max(...data.map(d => d.value), 1e-9)], range: [0, iw], nice: true });
      return (
        <svg width={width} height={h}>
          <Group left={m.left} top={m.top}>
            <GridColumns scale={x} height={ih} {...gridStyle} />
            {data.map(d => (
              <Group key={d.label}>
                <Bar x={0} y={y(d.label)} width={x(d.value)} height={y.bandwidth()} fill={d.color || COLORS.purple} rx={3} />
                <Text x={x(d.value) + 4} y={y(d.label) + y.bandwidth() / 2} verticalAnchor="middle" style={{ fontSize: 10, fill: '#475569' }}>{valueFormat(d.value)}</Text>
              </Group>
            ))}
            <AxisLeft scale={y} hideTicks {...leftAxisStyle} tickLabelProps={() => ({ fill: '#475569', fontSize: 11, textAnchor: 'end', dx: -6, dy: 3 })} />
            <AxisBottom top={ih} scale={x} numTicks={4} {...axisStyle} />
          </Group>
        </svg>
      );
    }}</ChartFrame>
  );
}

/** data: [{ label, value, color }] – dikey. */
export function VBarChart({ data, height = 240, valueFormat = v => v.toFixed(3) }) {
  const m = { top: 10, right: 10, bottom: 70, left: 70 };
  return (
    <ChartFrame height={height}>{({ width }) => {
      const iw = width - m.left - m.right, ih = height - m.top - m.bottom;
      const x = scaleBand({ domain: data.map(d => d.label), range: [0, iw], padding: 0.3 });
      const y = scaleLinear({ domain: [0, Math.max(...data.map(d => d.value), 1e-9)], range: [ih, 0], nice: true });
      return (
        <svg width={width} height={height}>
          <Group left={m.left} top={m.top}>
            <GridRows scale={y} width={iw} {...gridStyle} />
            {data.map(d => <Bar key={d.label} x={x(d.label)} y={y(d.value)} width={x.bandwidth()} height={ih - y(d.value)} fill={d.color || COLORS.blue} rx={3} />)}
            <AxisLeft scale={y} numTicks={4} tickFormat={valueFormat} {...leftAxisStyle} />
            <AxisBottom top={ih} scale={x} {...axisStyle} tickLabelProps={() => ({ fill: '#64748B', fontSize: 10, textAnchor: 'end', angle: -25, dx: -2, dy: -2 })} />
          </Group>
        </svg>
      );
    }}</ChartFrame>
  );
}
