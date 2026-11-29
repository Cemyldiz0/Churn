// Sayısal x üzerinde çok seriyi çizgi grafiği: ROC, kalibrasyon, eşik taraması, maliyet eğrisi.
// Köşegen referans, dikey referans çizgisi ve isteğe bağlı sağ eksen serisi destekler.
import { AxisBottom, AxisLeft, AxisRight } from '@visx/axis';
import { curveLinear, curveMonotoneX } from '@visx/curve';
import { localPoint } from '@visx/event';
import { GridRows } from '@visx/grid';
import { Group } from '@visx/group';
import { scaleLinear } from '@visx/scale';
import { AreaClosed, Bar, Line, LinePath } from '@visx/shape';
import { Text } from '@visx/text';
import { TooltipWithBounds, useTooltip } from '@visx/tooltip';
import ChartFrame, { DEFAULT_MARGIN, Legend, axisStyle, gridStyle, leftAxisStyle, tooltipStyles } from './ChartFrame';

/**
 * data: [{ [xKey]: number, ...series }]
 * series: [{ key, label, color, area, dashed, axis: 'left'|'right', dots }]
 * refDiagonal: true → (0,0)-(1,1); refX: number → dikey çizgi
 */
export default function LineChart({ data, xKey, series, xDomain, yDomain, rightDomain, xFormat = v => v, yFormat = v => v, rightFormat = v => v,
  refDiagonal = false, refX, refXLabel, height = 220, showLegend = true, smooth = true, marginLeft }) {
  const { showTooltip, hideTooltip, tooltipData, tooltipLeft, tooltipTop, tooltipOpen } = useTooltip();
  const hasRight = series.some(s => s.axis === 'right');
  const m = { ...DEFAULT_MARGIN, right: hasRight ? 48 : 16, left: marginLeft ?? DEFAULT_MARGIN.left };
  const leftS = series.filter(s => s.axis !== 'right'), rightS = series.filter(s => s.axis === 'right');
  const ext = (ss) => { const v = data.flatMap(d => ss.map(s => d[s.key])).filter(x => x != null); return [Math.min(...v), Math.max(...v)]; };
  const xs = data.map(d => d[xKey]);

  return (
    <>
      <ChartFrame height={height}>{({ width }) => {
        const iw = width - m.left - m.right, ih = height - m.top - m.bottom;
        const x = scaleLinear({ domain: xDomain || [Math.min(...xs), Math.max(...xs)], range: [0, iw] });
        const y = scaleLinear({ domain: yDomain || ext(leftS), range: [ih, 0], nice: !yDomain });
        const yr = scaleLinear({ domain: rightDomain || (rightS.length ? ext(rightS) : [0, 1]), range: [ih, 0], nice: true });
        const sc = s => (s.axis === 'right' ? yr : y);
        const curve = smooth ? curveMonotoneX : curveLinear;
        const onMove = (e) => {
          const p = localPoint(e); if (!p) return;
          const rel = p.x - m.left; let best = data[0], bd = Infinity;
          data.forEach(d => { const dx = Math.abs(x(d[xKey]) - rel); if (dx < bd) { bd = dx; best = d; } });
          showTooltip({ tooltipData: best, tooltipLeft: x(best[xKey]) + m.left, tooltipTop: m.top });
        };
        return (
          <svg width={width} height={height}>
            <Group left={m.left} top={m.top}>
              <GridRows scale={y} width={iw} {...gridStyle} />
              {refDiagonal && <Line from={{ x: x(0), y: y(0) }} to={{ x: x(1), y: y(1) }} stroke="#CFD3CB" strokeDasharray="5 5" />}
              {series.map(s => s.area && <AreaClosed key={'a' + s.key} data={data} x={d => x(d[xKey])} y={d => sc(s)(d[s.key])} yScale={sc(s)} curve={curve} fill={s.color} fillOpacity={0.12} stroke="none" />)}
              {series.map(s => <LinePath key={s.key} data={data} x={d => x(d[xKey])} y={d => sc(s)(d[s.key])} curve={curve} stroke={s.color} strokeWidth={2} strokeDasharray={s.dashed ? '4 4' : undefined} />)}
              {series.map(s => s.dots && data.map((d, i) => <circle key={s.key + i} cx={x(d[xKey])} cy={sc(s)(d[s.key])} r={3} fill={s.color} />))}
              {refX != null && (<>
                <Line from={{ x: x(refX), y: 0 }} to={{ x: x(refX), y: ih }} stroke="#1E5F74" strokeDasharray="4 4" />
                {refXLabel && <Text x={x(refX) + 4} y={10} style={{ fontSize: 10, fill: '#1E5F74' }}>{refXLabel}</Text>}
              </>)}
              {tooltipOpen && tooltipData && <Line from={{ x: x(tooltipData[xKey]), y: 0 }} to={{ x: x(tooltipData[xKey]), y: ih }} stroke="#9AA19A" strokeDasharray="3 3" />}
              <AxisLeft scale={y} numTicks={5} tickFormat={yFormat} {...leftAxisStyle} />
              {hasRight && <AxisRight left={iw} scale={yr} numTicks={4} tickFormat={rightFormat} {...axisStyle} tickLabelProps={() => ({ fill: '#9AA19A', fontSize: 10, textAnchor: 'start', dx: 4, dy: 3 })} />}
              <AxisBottom top={ih} scale={x} numTicks={6} tickFormat={xFormat} {...axisStyle} />
              <Bar x={0} y={0} width={iw} height={ih} fill="transparent" onMouseMove={onMove} onMouseLeave={hideTooltip} />
            </Group>
          </svg>
        );
      }}</ChartFrame>
      {tooltipOpen && tooltipData && (
        <TooltipWithBounds left={tooltipLeft} top={tooltipTop} style={tooltipStyles}>
          <strong>{xFormat(tooltipData[xKey])}</strong>
          {series.map(s => <div key={s.key} style={{ color: s.color }}>{s.label}: {(s.axis === 'right' ? rightFormat : yFormat)(tooltipData[s.key])}</div>)}
        </TooltipWithBounds>
      )}
      {showLegend && <Legend items={series.map(s => ({ label: s.label, color: s.color, dashed: s.dashed }))} />}
    </>
  );
}
