// Shared helpers: building DOM without innerHTML (run "why" texts and names are data),
// talking to the local server, and formatting numbers the way the pages show them.

export function h(tag, attrs, ...children) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === undefined || v === null || v === false) continue;
    if (k.startsWith('on')) el.addEventListener(k.slice(2), v);
    else if (k === 'style' && typeof v === 'object') Object.assign(el.style, v);
    else if (k === 'class') el.className = v;
    else el.setAttribute(k, v === true ? '' : v);
  }
  append(el, children);
  return el;
}

function append(el, children) {
  for (const c of children.flat(Infinity)) {
    if (c === undefined || c === null || c === false) continue;
    el.append(c instanceof Node ? c : String(c));
  }
}

export function svg(tag, attrs, ...children) {
  const el = document.createElementNS('http://www.w3.org/2000/svg', tag);
  for (const [k, v] of Object.entries(attrs || {})) if (v !== undefined && v !== null) el.setAttribute(k, v);
  for (const c of children.flat(Infinity)) if (c != null) el.append(c instanceof Node ? c : String(c));
  return el;
}

export class ApiError extends Error {
  constructor(message, status, body) { super(message); this.status = status; this.body = body; }
}

async function answer(res) {
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new ApiError(body.error || res.statusText, res.status, body);
  return body;
}

const cache = new Map();

// GET with a short memory, so going back to a page does not read the disk again.
export async function get(path, {fresh = false} = {}) {
  if (!fresh && cache.has(path)) return cache.get(path);
  const p = fetch('/api/' + path).then(answer);
  cache.set(path, p);
  p.catch(() => cache.delete(path));
  return p;
}

export function forget(prefix = '') {
  for (const k of [...cache.keys()]) if (k.startsWith(prefix)) cache.delete(k);
}

export async function post(path, body) {
  return answer(await fetch('/api/' + path, {
    method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body),
  }));
}

export const fmt = {
  int: (n) => (n === null || n === undefined) ? '—' : Math.round(n).toLocaleString('en-US'),
  pm: ([m, s], d = 1) => `${m.toFixed(d)} ± ${s.toFixed(d)}`,
  pct: (p) => `${Math.round(p * 100)}%`,
  usd: (n) => `$${n.toFixed(2)}`,
  secs: (s) => s == null ? '—' : s < 90 ? `${Math.round(s)} s` : `${(s / 60).toFixed(1)} min`,
  date: (iso) => new Date(iso + (iso.length === 10 ? 'T00:00:00' : '')).toLocaleDateString('en-GB', {day: 'numeric', month: 'short', year: 'numeric'}),
  range: (xs) => {
    if (!xs.length) return '';
    const sorted = [...xs].sort((a, b) => a - b);
    const run = sorted.every((v, i) => i === 0 || v === sorted[i - 1] + 1);
    return sorted.length === 1 ? `${sorted[0]}` : run ? `${sorted[0]}–${sorted.at(-1)}` : sorted.join(', ');
  },
};

export function plural(n, one, many = one + 's') { return `${fmt.int(n)} ${n === 1 ? one : many}`; }

export function errorBox(err) {
  return h('div', {class: 'err', role: 'alert'}, err.message || String(err));
}

// The brains of a run as one short line: "jev", or "sheep rules · wolf jev".
export function brainsLine(brains) {
  const t = (b) => b.profile && b.profile !== 'default' ? `${b.brain}/${b.profile}` : b.brain;
  const s = brains.sheep, w = brains.wolf;
  if (!s || !w) return Object.values(brains).map(t).join(' · ');
  return t(s) === t(w) ? t(s) : `sheep ${t(s)} · wolf ${t(w)}`;
}

export function debounce(fn, ms) {
  let id;
  return (...args) => { clearTimeout(id); id = setTimeout(() => fn(...args), ms); };
}
