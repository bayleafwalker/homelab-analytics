import React from "react";

// Axis labels used to be SVG <text> inside a viewBox that scales with the
// card: 9 viewBox units became ~5px on a phone and ~16px on a wide screen,
// and the thinning assumed a label width that only held at one size, so
// month labels overprinted each other (or each other's edges) depending on
// width and font. They are now HTML under the chart at a real font size,
// placed by percentage, and thinned further in narrow containers (see
// .chartAxis in globals.css). The labels shown are always the same number of
// points apart, counted back from the last one, so no month looks left out.

const MAX_LABELS = 6;

// Which labels to show, where (percent across the chart), how to anchor them,
// and their rank: rank 1 survives narrow containers, rank 2 does not.
export function axisLabels(labels, { width = 400, xPad = 8 } = {}) {
  const n = labels.length;
  if (n === 0) return [];
  const step = Math.ceil(n / MAX_LABELS);
  const shown = [];
  for (let index = n - 1; index >= 0; index -= step) shown.unshift(index);
  return shown.map((index, j) => {
    const fraction = (xPad + (n === 1 ? 0 : index / (n - 1)) * (width - 2 * xPad)) / width;
    const fromLast = shown.length - 1 - j;
    return {
      index,
      label: labels[index],
      left: Math.round(fraction * 10000) / 100,
      anchor: index === 0 ? "start" : index === n - 1 ? "end" : "middle",
      rank: shown.length <= 3 || fromLast % 2 === 0 ? 1 : 2,
    };
  });
}

export function SparklineChart({ series = [], labels = [], height = 100, width = 400 }) {
  const yPad = 10;
  const xPad = 8;
  const allValues = series.flatMap((s) => s.values).filter((v) => v != null);
  if (allValues.length === 0) return null;

  const globalMin = Math.min(...allValues, 0);  // always include 0 for zero-line
  const globalMax = Math.max(...allValues, 0);
  const range = globalMax - globalMin || 1;

  const toY = (v) => height - yPad - ((v - globalMin) / range) * (height - 2 * yPad);
  const toX = (i, total) => xPad + (i / Math.max(total - 1, 1)) * (width - 2 * xPad);

  const zeroY = toY(0);
  const ticks = axisLabels(labels, { width, xPad });

  return (
    <div className="chartWrap">
      <svg
        className="sparkline"
        viewBox={`0 0 ${width} ${height}`}
        preserveAspectRatio="none"
        aria-hidden="true"
      >
        {/* zero line */}
        <line x1={xPad} y1={zeroY} x2={width - xPad} y2={zeroY}
              stroke="var(--line)" strokeWidth="1" strokeDasharray="3 3" />
        {/* series polylines */}
        {series.map((s) => {
          const points = s.values
            .map((v, i) => `${toX(i, s.values.length)},${toY(v)}`)
            .join(" ");
          return (
            <polyline key={s.label} points={points}
                      fill="none" stroke={s.color} strokeWidth="2"
                      strokeLinejoin="round" strokeLinecap="round"
                      vectorEffect="non-scaling-stroke" />
          );
        })}
      </svg>
      {ticks.length ? (
        <div className="chartAxis" aria-hidden="true">
          {ticks.map((tick) => (
            <span
              key={`${tick.index}-${tick.label}`}
              className="chartAxisLabel"
              data-anchor={tick.anchor}
              data-rank={tick.rank}
              style={{ left: `${tick.left}%` }}
            >
              {tick.label}
            </span>
          ))}
        </div>
      ) : null}
      <div className="chartLegend">
        {series.map((s) => (
          <span key={s.label} className="chartLegendItem">
            <span className="chartLegendDot" style={{ background: s.color }} />
            {s.label}
          </span>
        ))}
      </div>
    </div>
  );
}
