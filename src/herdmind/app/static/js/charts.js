// Charts as SVG: population lines, the event timeline, sparklines and mean ± std bands.
// Sheep are green and wolves ink, as in the figures; deaths by cause above the timeline
// track, births below it.

import {svg} from './core.js';

export const COLORS = {sheep: '#4f8f2f', wolf: '#3d3550', eaten: '#e9806e', starved: '#9d93ad',
  disease: '#c99a1e', birth: '#4f8f2f', sheepBand: '#4f8f2f33', wolfBand: '#3d355033'};

function niceMax(v) {
  if (v <= 10) return 10;
  const step = 10 ** Math.floor(Math.log10(v));
  return Math.ceil(v / (step / 2)) * (step / 2);
}

function path(xs, x, y) {
  return xs.map((v, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)} ${y(v).toFixed(1)}`).join('');
}

function stepTicks(n) {
  const raw = n / 5, mag = 10 ** Math.floor(Math.log10(Math.max(raw, 1)));
  const step = [1, 2, 5, 10].map((m) => m * mag).find((s) => s >= raw) || mag * 10;
  const out = [];
  for (let s = 0; s <= n; s += step) out.push(s);
  return out;
}

// Population over time with a marker at `step`. onPick(step) on click.
// `total` fixes the step axis (a live run's chart does not stretch as it grows).
export function populationChart(series, {width = 520, height = 190, step = null, total = null, onPick = null} = {}) {
  const n = Math.max(total ?? series.sheep.length - 1, 1);
  const top = niceMax(Math.max(...series.sheep, ...series.wolf, 1));
  const L = 34, R = 10, T = 8, B = 22;
  const x = (i) => L + (i / n) * (width - L - R);
  const y = (v) => T + (1 - v / top) * (height - T - B);
  const g = svg('svg', {viewBox: `0 0 ${width} ${height}`, role: 'img',
    'aria-label': `Population over ${n} steps: sheep peak ${Math.max(...series.sheep)}, wolves peak ${Math.max(...series.wolf)}`});
  for (let i = 0; i <= 4; i++) {
    const v = (top / 4) * i;
    g.append(svg('line', {x1: L, x2: width - R, y1: y(v), y2: y(v), stroke: '#e6dccb'}),
      svg('text', {x: L - 6, y: y(v) + 4, 'text-anchor': 'end'}, Math.round(v)));
  }
  for (const s of stepTicks(n)) g.append(svg('text', {x: x(s), y: height - 6, 'text-anchor': 'middle'}, s));
  g.append(svg('path', {d: path(series.sheep, x, y), fill: 'none', stroke: COLORS.sheep, 'stroke-width': 2.5}),
    svg('path', {d: path(series.wolf, x, y), fill: 'none', stroke: COLORS.wolf, 'stroke-width': 2.5}));
  if (step !== null && step <= n) {
    g.append(svg('line', {x1: x(step), x2: x(step), y1: T, y2: height - B, stroke: COLORS.eaten, 'stroke-width': 1.5}));
    for (const k of ['sheep', 'wolf']) {
      if (series[k][step] !== undefined) g.append(svg('circle', {cx: x(step), cy: y(series[k][step]), r: 4, fill: COLORS[k], stroke: '#fffaf0', 'stroke-width': 2}));
    }
  }
  if (onPick) {
    g.style.cursor = 'pointer';
    g.addEventListener('click', (e) => {
      const r = g.getBoundingClientRect();
      const px = ((e.clientX - r.left) / r.width) * width;
      onPick(Math.max(0, Math.min(n, Math.round(((px - L) / (width - L - R)) * n))));
    });
  }
  return g;
}

// Deaths by cause above a track, births below, a handle at `step`. onPick(step) on click.
export function timeline(series, {width = 760, height = 64, step = null, total = null, onPick = null} = {}) {
  const n = Math.max(total ?? series.births.length - 1, 1);
  const mid = height / 2, track = 8;
  const deaths = series.births.map((_, i) => series.deaths.eaten[i] + series.deaths.starved[i] + series.deaths.disease[i]);
  const most = Math.max(...deaths, ...series.births, 1);
  const room = mid - track / 2 - 2;
  const x = (i) => (i / n) * (width - 4) + 2;
  const w = Math.max(1, (width - 4) / n * 0.8);
  const g = svg('svg', {viewBox: `0 0 ${width} ${height}`, role: 'img', 'aria-label': 'Births and deaths per step'});
  g.append(svg('rect', {x: 0, y: mid - track / 2, width, height: track, fill: COLORS.sheep, stroke: '#3d3550', 'stroke-width': 1.5}));
  series.births.forEach((b, i) => {
    let up = mid - track / 2;
    for (const c of ['eaten', 'starved', 'disease']) {
      const v = series.deaths[c][i];
      if (!v) continue;
      const hgt = (v / most) * room;
      up -= hgt;
      g.append(svg('rect', {x: x(i), y: up, width: w, height: hgt, fill: COLORS[c]}));
    }
    if (b) g.append(svg('rect', {x: x(i), y: mid + track / 2, width: w, height: (b / most) * room, fill: COLORS.birth}));
  });
  if (step !== null) {
    g.append(svg('rect', {x: x(step) - 5, y: mid - 11, width: 10, height: 22, fill: '#fffaf0', stroke: '#3d3550', 'stroke-width': 2}));
  }
  if (onPick) {
    g.style.cursor = 'pointer';
    g.addEventListener('click', (e) => {
      const r = g.getBoundingClientRect();
      onPick(Math.max(0, Math.min(series.births.length - 1, Math.round(((e.clientX - r.left) / r.width) * n))));
    });
  }
  return g;
}

export function timelineKey() {
  const k = (c, t) => svg('g', {}, svg('rect', {width: 8, height: 8, fill: COLORS[c]}), svg('text', {x: 12, y: 8}, t));
  return [['eaten', 'eaten'], ['starved', 'starved'], ['disease', 'disease'], ['birth', 'births below']].map(([c, t]) => {
    const s = svg('svg', {width: 100, height: 10}); s.append(k(c, t)); return s;
  });
}

function meanStd(seriesList, key) {
  const len = Math.min(...seriesList.map((s) => s[key].length));
  const mean = [], lo = [], hi = [];
  for (let i = 0; i < len; i++) {
    const vs = seriesList.map((s) => s[key][i]);
    const m = vs.reduce((a, b) => a + b, 0) / vs.length;
    const sd = vs.length > 1 ? Math.sqrt(vs.reduce((a, b) => a + (b - m) ** 2, 0) / (vs.length - 1)) : 0;
    mean.push(m); lo.push(Math.max(0, m - sd)); hi.push(m + sd);
  }
  return {mean, lo, hi};
}

// Mean ± 1 std of several runs' populations (or one line per run with mode 'runs').
export function band(seriesList, {width = 400, height = 150, mode = 'band', axis = true, top = null} = {}) {
  const g = svg('svg', {viewBox: `0 0 ${width} ${height}`, role: 'img',
    'aria-label': mode === 'band' ? `Mean ± 1 std of ${seriesList.length} runs` : `${seriesList.length} runs`});
  if (!seriesList.length) return g;
  const L = axis ? 26 : 1, T = 4, B = axis ? 6 : 1;
  const n = Math.max(...seriesList.map((s) => s.sheep.length)) - 1 || 1;
  const peak = top ?? niceMax(Math.max(...seriesList.flatMap((s) => [...s.sheep, ...s.wolf]), 1));
  const x = (i) => L + (i / n) * (width - L - 2);
  const y = (v) => T + (1 - v / peak) * (height - T - B);
  if (axis) {
    for (const v of [0, peak / 2, peak]) {
      g.append(svg('line', {x1: L, x2: width, y1: y(v), y2: y(v), stroke: '#e6dccb'}),
        svg('text', {x: L - 4, y: y(v) + 4, 'text-anchor': 'end'}, Math.round(v)));
    }
  }
  for (const key of ['sheep', 'wolf']) {
    if (mode === 'runs') {
      for (const s of seriesList) g.append(svg('path', {d: path(s[key], x, y), fill: 'none', stroke: COLORS[key], 'stroke-width': 1.2, opacity: seriesList.length > 1 ? 0.55 : 1}));
      continue;
    }
    const {mean, lo, hi} = meanStd(seriesList, key);
    const area = path(hi, x, y) + lo.map((v, i) => `L${x(lo.length - 1 - i).toFixed(1)} ${y(lo[lo.length - 1 - i]).toFixed(1)}`).join('') + 'Z';
    g.append(svg('path', {d: area, fill: COLORS[key + 'Band'] || COLORS.sheepBand}),
      svg('path', {d: path(mean, x, y), fill: 'none', stroke: COLORS[key], 'stroke-width': 2}));
  }
  return g;
}

// A card's small chart: every run's two lines.
export function sparkline(seriesList, {width = 170, height = 48} = {}) {
  return band(seriesList, {width, height, mode: 'runs', axis: false});
}
