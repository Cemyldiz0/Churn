// Dağılım grafiği, kategoriye göre renk. visx Circle + tooltip.
import { AxisBottom, AxisLeft } from '@visx/axis';
import { localPoint } from '@visx/event';
import { GridColumns, GridRows } from '@visx/grid';
import { Group } from '@visx/group';
import { scaleLinear } from '@visx/scale';
import { Circle } from '@visx/shape';
import { TooltipWithBounds, useTooltip } from '@visx/tooltip';
import ChartFrame, { Legend, axisStyle, gridStyle, leftAxisStyle, tooltipStyles } from './ChartFrame';
import { COLORS } from '../../theme';

/** data: [{ x, y, group, ...extra }]; colors: { group: color } */
export default function ScatterChart({ data, colors, xLabel, yLabel, height = 300, tooltipFormat }) {
  const { showTooltip, hideTooltip, tooltipData, tooltipLeft, tooltipTop, tooltipOpen } = useTooltip();
  const m = { top: 10, right: 16, bottom: 44, left: 48 };
  const xs = data.map(d => d.x), ys = data.map(d => d.y);
  const groups = [...new Set(data.map(d => d.group))];
  return (
    <>
      <ChartFrame height={height}>{({ width }) => {
        const iw = width - m.left - m.right, ih = height - m.top - m.bottom;
        const x = scaleLinear({ domain: [Math.min(...xs), Math.max(...xs)], range: [0, iw], nice: true });
        const y = scaleLinear({ domain: [Math.min(...ys), Math.max(...ys)], range: [ih, 0], nice: true });
        const onMove = (e) => {
          const p = localPoint(e); if (!p) return;
          const px = p.x - m.left, py = p.y - m.top;
          let best = null, bd = 100;
          for (const d of data) { const dd = (x(d.x) - px) ** 2 + (y(d.y) - py) ** 2; if (dd < bd) { bd = dd; best = d; } }
          if (best) showTooltip({ tooltipData: best, tooltipLeft: x(best.x) + m.left, tooltipTop: y(best.y) + m.top }); else hideTooltip();
        };
        return (
          <svg width={width} height={height} onMouseMove={onMove} onMouseLeave={hideTooltip}>
            <Group left={m.left} top={m.top}>
              <GridRows scale={y} width={iw} {...gridStyle} /><GridColumns scale={x} height={ih} {...gridStyle} />
              {data.map((d, i) => <Circle key={i} cx={x(d.x)} cy={y(d.y)} r={3} fill={colors[d.group] || COLORS.slate} fillOpacity={0.55} />)}
              <AxisLeft scale={y} numTicks={5} {...leftAxisStyle} label={yLabel} labelProps={{ fill: '#6F776F', fontSize: 11, textAnchor: 'middle' }} labelOffset={30} />
              <AxisBottom top={ih} scale={x} numTicks={6} {...axisStyle} label={xLabel} labelProps={{ fill: '#6F776F', fontSize: 11, textAnchor: 'middle' }} labelOffset={14} />
            </Group>
          </svg>
        );
      }}</ChartFrame>
      {tooltipOpen && tooltipData && (
        <TooltipWithBounds left={tooltipLeft} top={tooltipTop} style={tooltipStyles}>
          {tooltipFormat ? tooltipFormat(tooltipData) : <><strong>{tooltipData.group}</strong><div>x {tooltipData.x.toFixed(2)} · y {tooltipData.y.toFixed(2)}</div></>}
        </TooltipWithBounds>
      )}
      <Legend items={groups.map(g => ({ label: g, color: colors[g] || COLORS.slate }))} />
    </>
  );
}
