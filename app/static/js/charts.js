import { el, fmtNum, fmtSignedPP } from './utils.js?v=5';
import { showTooltip, hideTooltip } from './tooltip.js?v=5';

const NS = 'http://www.w3.org/2000/svg';

function svgEl(tag, attrs = {}, text = null) {
  const node = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v !== null && v !== undefined) node.setAttribute(k, String(v));
  }
  if (text !== null && text !== undefined) node.textContent = String(text);
  return node;
}

export function withTableToggle(title, chartNode, columns, rows) {
  const wrap = el('div', { class: 'chart-box' });
  const head = el('div', { class: 'card-head' },
    el('span', { class: 'caption' }, title),
    el('button', { class: 'pill-btn no-print', type: 'button' }, 'View as table'),
  );
  const tableWrap = el('div', { class: 'table-wrap', hidden: true });
  const table = el('table', { class: 'data-table' },
    el('thead', {}, el('tr', {}, ...columns.map((c) => el('th', {}, c)))),
    el('tbody', {}, ...rows.map((r) => el('tr', {}, ...r.map((cell) => el('td', {}, String(cell ?? '—')))))),
  );
  tableWrap.appendChild(table);

  const toggleBtn = head.querySelector('button');
  let tableMode = false;
  toggleBtn.addEventListener('click', () => {
    tableMode = !tableMode;
    chartNode.hidden = tableMode;
    tableWrap.hidden = !tableMode;
    toggleBtn.textContent = tableMode ? 'View as chart' : 'View as table';
  });

  wrap.append(head, chartNode, tableWrap);
  return wrap;
}

export function emptyChartFrame(subtitle = 'Awaiting outputs/results.sqlite') {
  const W = 680;
  const H = 220;
  const svg = svgEl('svg', {
    viewBox: `0 0 ${W} ${H}`,
    class: 'chart-svg',
    role: 'img',
    'aria-label': subtitle,
  });
  for (let i = 0; i <= 4; i++) {
    const y = 30 + i * 38;
    svg.appendChild(svgEl('line', { x1: 48, y1: y, x2: W - 24, y2: y, class: 'chart-grid' }));
  }
  svg.appendChild(svgEl('rect', {
    x: 150, y: 74, width: 380, height: 64, rx: 12,
    fill: 'rgba(15, 23, 42, 0.45)', stroke: 'rgba(251, 191, 36, 0.45)', 'stroke-dasharray': '5 4',
  }));
  svg.appendChild(svgEl('text', {
    x: W / 2, y: 102, 'text-anchor': 'middle', class: 'chart-value-label',
  }, 'No fabricated metrics'));
  svg.appendChild(svgEl('text', {
    x: W / 2, y: 122, 'text-anchor': 'middle', class: 'chart-label',
  }, subtitle));
  return svg;
}

function largestRemainder(values, total, decimals = 1) {
  const s = 10 ** decimals;
  const target = Math.round(total * s);
  const floors = values.map((v) => Math.floor(v * s));
  const rem = target - floors.reduce((a, b) => a + b, 0);
  if (rem >= 0 && rem <= values.length) {
    const order = values.map((v, i) => [i, v * s - floors[i]]).sort((a, b) => b[1] - a[1]);
    for (let k = 0; k < rem; k++) floors[order[k][0]] += 1;
  }
  return floors.map((f) => f / s);
}

export function waterfall(rows, { showRanges = true, onBarClick = null } = {}) {
  const W = 780;
  const H = 310;
  const m = { top: 28, right: 24, bottom: 58, left: 54 };
  const pw = W - m.left - m.right;
  const ph = H - m.top - m.bottom;

  const bars = rows.filter((r) => r.kind !== 'total');
  const totalVal = bars.reduce((s, b) => s + b.pp, 0);
  const shownBars = largestRemainder(bars.map((b) => b.pp), totalVal, 1);
  const totalRow = rows.find((r) => r.kind === 'total') || { cause: 'Total', pp: totalVal };
  const items = [
    ...bars.map((b, i) => ({ ...b, pp_shown: shownBars[i] })),
    { ...totalRow, pp_shown: Math.round(totalRow.pp * 10) / 10 },
  ];

  let run = 0;
  const pts = items.map((item) => {
    if (item.kind === 'total' || item.cause === 'Total') {
      const y0 = 0;
      const y1 = item.pp;
      return { ...item, start: y0, end: y1 };
    }
    const start = run;
    const end = run + item.pp;
    run = end;
    return { ...item, start, end };
  });

  const allVals = [0];
  pts.forEach((p) => {
    allVals.push(p.start, p.end);
    if (showRanges && p.low !== null && p.low !== undefined) allVals.push(p.start + p.low, p.start + p.high);
  });
  const minV = Math.min(...allVals) - 1.4;
  const maxV = Math.max(...allVals) + 1.4;
  const span = Math.max(1e-6, maxV - minV);
  const yScale = (v) => m.top + ((maxV - v) / span) * ph;

  const svg = svgEl('svg', {
    viewBox: `0 0 ${W} ${H}`,
    class: 'chart-svg',
    role: 'img',
    'aria-label': 'Q2 to Q3 Revenue Bridge waterfall chart in percentage points',
  });

  // Grid & Zero line
  const ticks = 5;
  for (let i = 0; i <= ticks; i++) {
    const v = minV + (span * i) / ticks;
    const y = yScale(v);
    svg.appendChild(svgEl('line', { x1: m.left, y1: y, x2: W - m.right, y2: y, class: 'chart-grid' }));
    svg.appendChild(svgEl('text', { x: m.left - 8, y: y + 4, 'text-anchor': 'end', class: 'chart-label' }, fmtNum(v, 1)));
  }
  const yZero = yScale(0);
  svg.appendChild(svgEl('line', { x1: m.left, y1: yZero, x2: W - m.right, y2: yZero, class: 'chart-axis' }));

  const slot = pw / Math.max(pts.length, 1);
  const barW = Math.min(68, slot * 0.62);

  // Running total ghost polyline
  const polyPts = pts
    .filter((p) => p.kind !== 'total')
    .map((p, i) => `${(m.left + slot * i + slot / 2).toFixed(1)},${yScale(p.end).toFixed(1)}`)
    .join(' ');
  if (polyPts) {
    svg.appendChild(svgEl('polyline', {
      points: polyPts,
      fill: 'none',
      stroke: 'rgba(34, 211, 238, 0.45)',
      'stroke-width': 1.5,
      'stroke-dasharray': '4 3',
      class: 'draw-path',
    }));
  }

  pts.forEach((p, idx) => {
    const cx = m.left + slot * idx + slot / 2;
    const x = cx - barW / 2;
    const yTop = yScale(Math.max(p.start, p.end));
    const yBot = yScale(Math.min(p.start, p.end));
    const h = Math.max(3, yBot - yTop);

    let cls = 'chart-bar-pos';
    if (p.kind === 'total' || p.cause === 'Total') cls = 'chart-bar-total';
    else if (p.kind === 'unexplained') cls = 'chart-bar-unexplained';
    else if (p.pp < 0) cls = 'chart-bar-neg';

    const g = svgEl('g', { class: 'chart-interactive', tabindex: '0' });
    const rect = svgEl('rect', { x, y: yTop, width: barW, height: h, rx: 6, class: cls });
    g.appendChild(rect);

    let whiskerTop = yTop;
    let whiskerBot = yBot;
    if (showRanges && p.low !== null && p.low !== undefined && p.high !== null && p.high !== undefined) {
      const yLo = yScale(p.start + p.low);
      const yHi = yScale(p.start + p.high);
      whiskerTop = Math.min(yTop, yLo, yHi);
      whiskerBot = Math.max(yBot, yLo, yHi);
      g.appendChild(svgEl('line', { x1: cx, y1: yLo, x2: cx, y2: yHi, class: 'chart-whisker' }));
      g.appendChild(svgEl('line', { x1: cx - 7, y1: yLo, x2: cx + 7, y2: yLo, class: 'chart-whisker' }));
      g.appendChild(svgEl('line', { x1: cx - 7, y1: yHi, x2: cx + 7, y2: yHi, class: 'chart-whisker' }));
    }

    const labelY = p.pp >= 0 ? whiskerTop - 8 : whiskerBot + 15;
    g.appendChild(svgEl('text', { x: cx, y: labelY, 'text-anchor': 'middle', class: 'chart-value-label' }, fmtSignedPP(p.pp_shown ?? p.pp)));

    const shortName = p.cause.length > 14 ? `${p.cause.slice(0, 13)}…` : p.cause;
    const tickY = H - m.bottom + 18 + (idx % 2) * 14;
    g.appendChild(svgEl('text', { x: cx, y: tickY, 'text-anchor': 'middle', class: 'chart-label' }, shortName));

    const lines = [
      `${p.cause}: ${fmtSignedPP(p.pp)}`,
      p.low !== null && p.low !== undefined ? `Range: ${fmtSignedPP(p.low)} to ${fmtSignedPP(p.high)}` : 'Range: n/a',
      `Confidence: ${p.confidence || 'n/a'}`,
    ];
    g.addEventListener('pointerenter', (e) => showTooltip(e.clientX, e.clientY, lines));
    g.addEventListener('pointermove', (e) => showTooltip(e.clientX, e.clientY, lines));
    g.addEventListener('pointerleave', hideTooltip);
    if (onBarClick) {
      g.addEventListener('click', () => onBarClick(p));
      g.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); onBarClick(p); } });
    }
    svg.appendChild(g);
  });

  return svg;
}

export function dotWhisker(rows) {
  const W = 680;
  const H = 90 + rows.length * 52;
  const m = { top: 24, right: 68, bottom: 32, left: 210 };
  const pw = W - m.left - m.right;
  const vals = [0, ...rows.flatMap((r) => [r.ci_low, r.ci_high, r.diff ?? r.estimate])].map(Number);
  const minV = Math.min(...vals);
  const maxV = Math.max(...vals);
  const pad = Math.max(0.1, (maxV - minV) * 0.15);
  const xScale = (v) => m.left + ((v - (minV - pad)) / Math.max(1e-6, (maxV - minV) + 2 * pad)) * pw;

  const svg = svgEl('svg', { viewBox: `0 0 ${W} ${H}`, class: 'chart-svg', role: 'img', 'aria-label': 'Point estimates with 95% confidence intervals' });
  const x0 = xScale(0);
  svg.appendChild(svgEl('line', { x1: x0, y1: m.top, x2: x0, y2: H - m.bottom, class: 'chart-axis', 'stroke-dasharray': '4 4' }));

  rows.forEach((r, idx) => {
    const y = m.top + 28 + idx * 50;
    const est = Number(r.diff ?? r.estimate);
    const lo = Number(r.ci_low);
    const hi = Number(r.ci_high);
    const lbl = r.metric.length > 28 ? `${r.metric.slice(0, 27)}…` : r.metric;
    svg.appendChild(svgEl('text', { x: m.left - 12, y: y + 4, 'text-anchor': 'end', class: 'chart-label' }, lbl));
    svg.appendChild(svgEl('line', { x1: xScale(lo), y1: y, x2: xScale(hi), y2: y, class: 'chart-whisker draw-path' }));
    svg.appendChild(svgEl('circle', { cx: xScale(est), cy: y, r: 6, fill: est >= 0 ? 'var(--pos)' : 'var(--neg)' }));
    svg.appendChild(svgEl('text', { x: xScale(hi) + 10, y: y + 4, class: 'chart-value-label' }, fmtNum(est, 2)));
  });
  return svg;
}

export function lineChart(points, { markerWeek = null } = {}) {
  const W = 740;
  const H = 260;
  const m = { top: 24, right: 24, bottom: 42, left: 54 };
  const pw = W - m.left - m.right;
  const ph = H - m.top - m.bottom;

  const weeks = [...new Set(points.map((p) => p.week))];
  const regions = [...new Set(points.map((p) => p.region))];
  const vals = points.map((p) => Number(p.value));
  const minV = Math.min(...vals, 0);
  const maxV = Math.max(...vals, 1);
  const xScale = (w) => m.left + (weeks.indexOf(w) / Math.max(1, weeks.length - 1)) * pw;
  const yScale = (v) => m.top + ((maxV - v) / Math.max(1e-6, maxV - minV)) * ph;

  const svg = svgEl('svg', { viewBox: `0 0 ${W} ${H}`, class: 'chart-svg', role: 'img', 'aria-label': 'Weekly event study comparison' });
  const colors = ['var(--accent-cyan)', 'var(--accent-magenta)', 'var(--accent-violet)'];

  if (markerWeek && weeks.includes(markerWeek)) {
    const mx = xScale(markerWeek);
    svg.appendChild(svgEl('rect', { x: m.left, y: m.top, width: Math.max(0, mx - m.left), height: ph, fill: 'rgba(148, 163, 184, 0.08)' }));
    svg.appendChild(svgEl('line', { x1: mx, y1: m.top, x2: mx, y2: H - m.bottom, stroke: 'var(--warn)', 'stroke-dasharray': '5 4', 'stroke-width': 1.8 }));
    svg.appendChild(svgEl('text', { x: mx + 6, y: m.top + 14, class: 'chart-label', fill: 'var(--warn)' }, '1 Sep +15%'));
  }

  regions.forEach((reg, rIdx) => {
    const rPts = points.filter((p) => p.region === reg);
    const d = rPts.map((p, i) => `${i === 0 ? 'M' : 'L'} ${xScale(p.week).toFixed(1)} ${yScale(p.value).toFixed(1)}`).join(' ');
    svg.appendChild(svgEl('path', { d, fill: 'none', stroke: colors[rIdx % colors.length], 'stroke-width': 2.5, class: 'draw-path' }));
  });

  weeks.filter((_, i) => i % Math.max(1, Math.ceil(weeks.length / 6)) === 0).forEach((w) => {
    svg.appendChild(svgEl('text', { x: xScale(w), y: H - 14, 'text-anchor': 'middle', class: 'chart-label' }, w));
  });
  return svg;
}

export function areaChart(unitRows) {
  const W = 640;
  const H = 220;
  const m = { top: 24, right: 24, bottom: 38, left: 56 };
  const pw = W - m.left - m.right;
  const ph = H - m.top - m.bottom;

  const maxV = Math.max(1, ...unitRows.flatMap((r) => [r.net_revenue, r.payout, Math.abs(r.net_after_payout)]));
  const minV = Math.min(0, ...unitRows.map((r) => r.net_after_payout));
  const yScale = (v) => m.top + ((maxV - v) / Math.max(1e-6, maxV - minV)) * ph;

  const svg = svgEl('svg', { viewBox: `0 0 ${W} ${H}`, class: 'chart-svg', role: 'img', 'aria-label': 'Referral unit economics revenue versus payout' });
  svg.appendChild(svgEl('line', { x1: m.left, y1: yScale(0), x2: W - m.right, y2: yScale(0), class: 'chart-axis' }));

  const slot = pw / Math.max(1, unitRows.length);
  unitRows.forEach((r, idx) => {
    const cx = m.left + slot * idx + slot / 2;
    const revH = Math.abs(yScale(r.net_revenue) - yScale(0));
    const payH = Math.abs(yScale(r.payout) - yScale(0));
    svg.appendChild(svgEl('rect', { x: cx - 34, y: yScale(r.net_revenue), width: 28, height: revH, rx: 5, class: 'chart-bar-pos' }));
    svg.appendChild(svgEl('rect', { x: cx + 6, y: yScale(r.payout), width: 28, height: payH, rx: 5, class: 'chart-bar-neg' }));
    svg.appendChild(svgEl('text', { x: cx, y: H - 12, 'text-anchor': 'middle', class: 'chart-label' }, `${r.horizon_days}d horizon`));
  });
  return svg;
}

export function barPairs(items, labelA = 'Q2', labelB = 'Q3') {
  const W = 680;
  const H = 54 + items.length * 48;
  const m = { top: 24, right: 32, bottom: 24, left: 220 };
  const pw = W - m.left - m.right;
  const maxV = Math.max(0.01, ...items.flatMap((i) => [i.a, i.b]));

  const svg = svgEl('svg', { viewBox: `0 0 ${W} ${H}`, class: 'chart-svg', role: 'img', 'aria-label': `${labelA} vs ${labelB} paired horizontal bars` });
  items.forEach((item, idx) => {
    const y = m.top + idx * 48;
    const lbl = item.label.length > 28 ? `${item.label.slice(0, 27)}…` : item.label;
    svg.appendChild(svgEl('text', { x: m.left - 10, y: y + 18, 'text-anchor': 'end', class: 'chart-label' }, lbl));
    svg.appendChild(svgEl('rect', { x: m.left, y, width: (item.a / maxV) * pw, height: 12, rx: 4, fill: 'var(--accent-cyan)' }));
    svg.appendChild(svgEl('rect', { x: m.left, y: y + 16, width: (item.b / maxV) * pw, height: 12, rx: 4, fill: 'var(--accent-violet)' }));
  });
  return svg;
}

export function funnel(stages) {
  const maxVal = Math.max(1, ...stages.flatMap((s) => [s.referred, s.organic]));
  return barPairs(
    stages.map((s) => ({ label: s.stage, a: s.referred, b: s.organic })),
    'Referred',
    'Organic',
  );
}

export function gauge(value, label, { max = 1.0, ok = true } = {}) {
  const W = 240;
  const H = 135;
  const cx = 120;
  const cy = 110;
  const r = 78;
  const pct = Math.max(0, Math.min(1, value / max));
  const angle = Math.PI * (1 - pct);
  const ex = cx + r * Math.cos(angle);
  const ey = cy - r * Math.sin(angle);

  const svg = svgEl('svg', { viewBox: `0 0 ${W} ${H}`, class: 'chart-svg', role: 'img', 'aria-label': label });
  svg.appendChild(svgEl('path', { d: `M ${cx - r} ${cy} A ${r} ${r} 0 0 1 ${cx + r} ${cy}`, fill: 'none', stroke: 'var(--surface-border)', 'stroke-width': 12, 'stroke-linecap': 'round' }));
  svg.appendChild(svgEl('path', { d: `M ${cx - r} ${cy} A ${r} ${r} 0 0 1 ${ex.toFixed(1)} ${ey.toFixed(1)}`, fill: 'none', stroke: ok ? 'var(--pos)' : 'var(--neg)', 'stroke-width': 12, 'stroke-linecap': 'round', class: 'draw-path' }));
  svg.appendChild(svgEl('text', { x: cx, y: cy - 18, 'text-anchor': 'middle', class: 'chart-value-label' }, fmtNum(value, 3)));
  svg.appendChild(svgEl('text', { x: cx, y: cy + 4, 'text-anchor': 'middle', class: 'chart-label' }, label));
  return svg;
}

export function sparkline(values) {
  const W = 140;
  const H = 36;
  const pts = values.length ? values : [0, 0];
  const minV = Math.min(...pts);
  const maxV = Math.max(...pts);
  const d = pts.map((v, i) => {
    const x = (i / Math.max(1, pts.length - 1)) * (W - 8) + 4;
    const y = H - 4 - ((v - minV) / Math.max(1e-6, maxV - minV)) * (H - 8);
    return `${i === 0 ? 'M' : 'L'} ${x.toFixed(1)} ${y.toFixed(1)}`;
  }).join(' ');
  const svg = svgEl('svg', { viewBox: `0 0 ${W} ${H}`, class: 'chart-svg', role: 'img', 'aria-label': 'Trend sparkline' });
  svg.appendChild(svgEl('path', { d, fill: 'none', stroke: 'var(--accent-cyan)', 'stroke-width': 2 }));
  return svg;
}
