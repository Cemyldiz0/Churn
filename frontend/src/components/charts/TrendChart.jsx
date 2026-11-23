// Kategorik x (ay) üzerinde alan + çizgi serileri. visx: scaleBand/scaleLinear, AreaClosed, LinePath, Axis, Grid, tooltip.
import { useCallback } from 'react';
import { AxisBottom, AxisLeft } from '@visx/axis';
import { curveMonotoneX } from '@visx/curve';
import { localPoint } from '@visx/event';
import { GridRows } from '@visx/grid';
import { Group } from '@visx/group';
import { scaleLinear, scalePoint } from '@visx/scale';
import { AreaClosed, Bar, Line, LinePath } from '@visx/shape';
import { TooltipWithBounds, useTooltip } from '@visx/tooltip';
import ChartFrame, { DEFAULT_MARGIN, Legend, axisStyle, gridStyle, leftAxisStyle, tooltipStyles } from './ChartFrame';

/**
 * data: [{ [xKey]: 'label', ...series keys }]
 * series: [{ key, label, color, type: 'area'|'line', dashed }]
 */
export default function TrendChart({ data, xKey, series, yDomain, yFormat = v => v, height = 240, showLegend = true }) {
  const { showTooltip, hideTooltip, tooltipData, tooltipLeft, tooltipTop, tooltipOpen } = useTooltip();
  const m = DEFAULT_MARGIN;
  const allY = data.flatMap(d => series.map(s => d[s.key])).filter(v => v != null);
  const domain = yDomain || [Math.min(...allY), Math.max(...allY)];

  return (
    <>
      <ChartFrame height={height}>{({ width }) => {
        const iw = width - m.left - m.right, ih = height - m.top - m.bottom;
        const x = scalePoint({ domain: data.map(d => d[xKey]), range: [0, iw], padding: 0.3 });
        const y = scaleLinear({ domain, range: [ih, 0], nice: true });
        const tickEvery = Math.max(1, Math.ceil(data.length / Math.max(1, Math.floor(iw / 70))));
        const onMove = (e) => {
          const { x: px } = localPoint(e) || { x: 0 };
          const rel = px - m.left;
          let best = data[0], bd = Infinity;
          data.forEach(d => { const dx = Math.abs(x(d[xKey]) - rel); if (dx < bd) { bd = dx; best = d; } });
          showTooltip({ tooltipData: best, tooltipLeft: x(best[xKey]) + m.left, tooltipTop: m.top });
        };
        return (
          <svg width={width} height={height}>
            <Group left={m.left} top={m.top}>
              <GridRows scale={y} width={iw} {...gridStyle} />
              {series.map(s => s.type === 'area' && (
                <AreaClosed key={s.key} data={data} x={d => x(d[xKey])} y={d => y(d[s.key])} yScale={y} curve={curveMonotoneX} fill={s.color} fillOpacity={0.12} stroke="none" />
              ))}
              {series.map(s => (
                <LinePath key={s.key} data={data} x={d => x(d[xKey])} y={d => y(d[s.key])} curve={curveMonotoneX} stroke={s.color} strokeWidth={2} strokeDasharray={s.dashed ? '5 3' : undefined} />
              ))}
              {tooltipOpen && tooltipData && <Line from={{ x: x(tooltipData[xKey]), y: 0 }} to={{ x: x(tooltipData[xKey]), y: ih }} stroke="#94A3B8" strokeDasharray="3 3" />}
              <AxisLeft scale={y} numTicks={5} tickFormat={yFormat} {...leftAxisStyle} />
              <AxisBottom top={ih} scale={x} tickValues={data.map(d => d[xKey]).filter((_, i) => i % tickEvery === 0)} {...axisStyle} />
              <Bar x={0} y={0} width={iw} height={ih} fill="transparent" onMouseMove={onMove} onMouseLeave={hideTooltip} />
            </Group>
          </svg>
        );
      }}</ChartFrame>
      {tooltipOpen && tooltipData && (
        <TooltipWithBounds left={tooltipLeft} top={tooltipTop} style={tooltipStyles}>
          <strong>{tooltipData[xKey]}</strong>
          {series.map(s => <div key={s.key} style={{ color: s.color }}>{s.label}: {yFormat(tooltipData[s.key])}</div>)}
        </TooltipWithBounds>
      )}
      {showLegend && <Legend items={series.map(s => ({ label: s.label, color: s.color, dashed: s.dashed }))} />}
    </>
  );
}
