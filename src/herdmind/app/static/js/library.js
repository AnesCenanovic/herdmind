// The library: one entry per batch, as cards or a table. Filters live in the URL, so a
// filtered view can be bookmarked and Back restores it.

import {h, get, fmt, plural} from './core.js';
import {drawThumb} from './draw.js';
import {sparkline} from './charts.js';

const PURPOSE_TIPS = {
  try: 'An early look: often one seed and a short run. Never a result.',
  demo: 'For looking: a catalogue setup or a batch started from this app. Not in the run log.',
  balance: 'Sweeps that tune a world\'s numbers. Several seeds of one setup.',
  eval: 'What results rest on: 5+ seeds per setup, mean ± std.',
  distill: 'Data and training runs for the small local model.',
};
const BRAINS = ['random', 'rules', 'jev', 'decider', 'mixed'];

function setQuery(query) {
  const q = new URLSearchParams(Object.entries(query).filter(([, v]) => v));
  location.hash = '#/library' + (q.toString() ? '?' + q : '');
}

function matches(b, query) {
  if (query.purpose && b.purpose !== query.purpose) return false;
  if (query.world && !b.worlds.includes(query.world)) return false;
  if (query.brain && !b.brains.some((l) => l.split(/[+@]/).includes(query.brain))) return false;
  if (query.q) {
    const text = [b.name, b.why, ...b.worlds, ...b.variants, ...b.brains].join(' ').toLowerCase();
    if (!query.q.toLowerCase().split(/\s+/).every((w) => text.includes(w))) return false;
  }
  return true;
}

export function metaLine(b) {
  const world = b.worlds.map((w) => w + b.variants.map((v) => `~${v}`).join('')).join(', ');
  const seeds = b.seeds.length === 1 ? `seed ${b.seeds[0]}` : `seeds ${fmt.range(b.seeds)}`;
  const steps = b.steps.length === 1 ? `${b.steps[0]} steps` : `${fmt.range(b.steps)} steps`;
  return [world, b.brains.join(' / '), seeds, steps, plural(b.runs.length, 'run')].join(' · ');
}

// Thumbnail and sparkline are read only when the card scrolls into view.
const observer = new IntersectionObserver((entries) => {
  for (const e of entries) {
    if (!e.isIntersecting) continue;
    observer.unobserve(e.target);
    e.target.dispatchEvent(new Event('visible'));
  }
}, {rootMargin: '200px'});

export function thumb(batch, run, px = 3) {
  const box = h('div', {class: 'thumb', style: {width: `${32 * px + 6}px`, height: `${32 * px + 6}px`}});
  if (!run) return box;
  box.addEventListener('visible', async () => {
    try {
      const data = await get(`run/${encodeURIComponent(batch)}/${encodeURIComponent(run)}/start`);
      const c = drawThumb(h('canvas', {role: 'img', 'aria-label': 'Starting map'}), data, px);
      box.style.width = box.style.height = '';
      box.replaceChildren(c);
    } catch { /* a run without a ledger keeps a blank thumbnail */ }
  });
  observer.observe(box);
  return box;
}

function spark(b) {
  const box = h('div', {class: 'spark'}, h('div', {style: {height: '48px'}}));
  box.addEventListener('visible', async () => {
    try {
      const d = await get(`batch/${encodeURIComponent(b.name)}`);
      box.replaceChildren(sparkline(d.runs.map((r) => r.series)),
        h('div', {class: 'tiny', style: {color: 'var(--accent)'}}, 'sheep · wolves, every run'));
    } catch { box.replaceChildren(); }
  });
  observer.observe(box);
  return box;
}

function card(b) {
  return h('a', {class: 'card', href: `#/batch/${encodeURIComponent(b.name)}`},
    thumb(b.name, b.runs[0]),
    h('div', {class: 'body'},
      h('div', {class: 'row', style: {gap: '10px'}},
        h('span', {class: `purpose ${b.purpose}`}, b.purpose),
        h('span', {class: 'name'}, b.name), h('span', {class: 'small muted'}, fmt.date(b.date)),
        b.variants.map((v) => h('span', {class: 'chip dash tag'}, `variant ${v}`)),
        b.complete < b.runs.length ? h('span', {class: 'flag'}, `${b.runs.length - b.complete} unfinished`) : null),
      h('div', {}, b.why || h('span', {class: 'muted'}, 'no why recorded')),
      h('div', {class: 'small muted'}, metaLine(b))),
    spark(b));
}

function table(list) {
  return h('table', {class: 'lt'},
    h('thead', {}, h('tr', {}, ['Batch', 'Purpose', 'World', 'Brains', 'Seeds', 'Steps', 'Runs', 'Date', 'Trend']
      .map((t) => h('th', {class: ['Runs', 'Seeds', 'Steps'].includes(t) ? 'r' : null}, t)))),
    h('tbody', {}, list.map((b) => h('tr', {},
      h('td', {}, h('a', {href: `#/batch/${encodeURIComponent(b.name)}`, style: {fontWeight: 800, fontSize: '14px'}}, b.name),
        h('div', {class: 'muted'}, b.why)),
      h('td', {}, h('span', {class: `purpose ${b.purpose}`}, b.purpose)),
      h('td', {}, b.worlds.join(', '), b.variants.map((v) => h('div', {class: 'tiny muted'}, `~${v}`))),
      h('td', {}, b.brains.join(' / ')),
      h('td', {class: 'r'}, fmt.range(b.seeds)),
      h('td', {class: 'r'}, fmt.range(b.steps)),
      h('td', {class: 'r'}, b.runs.length),
      h('td', {}, fmt.date(b.date)),
      h('td', {}, spark(b))))));
}

function chipGroup(title, guide, values, key, query, tips = {}) {
  return h('div', {},
    h('div', {class: 'row', style: {gap: '8px', marginBottom: '8px'}},
      h('h2', {class: 'h2', style: {fontSize: '24px', margin: 0}}, title),
      h('a', {class: 'q', href: `#/guide/${guide}`, 'aria-label': `What are ${title.toLowerCase()}?`}, '?')),
    h('div', {class: 'chips'}, values.map((v) => h('button', {
      class: 'chip', 'aria-pressed': query[key] === v ? 'true' : 'false', 'data-tip': tips[v],
      onclick: () => setQuery({...query, [key]: query[key] === v ? '' : v}),
    }, v))));
}

export async function render(main, {query}) {
  main.append(h('div', {class: 'loading'}, 'Reading runs/…'));
  const lib = await get('library', {fresh: true});
  const all = lib.batches;
  const worlds = [...new Set(all.flatMap((b) => b.worlds))].sort();
  const sort = query.sort || 'new';
  let list = all.filter((b) => matches(b, query));
  if (sort === 'old') list = [...list].reverse();
  if (sort === 'name') list = [...list].sort((a, b) => a.slug.localeCompare(b.slug));
  const view = query.view === 'table' ? 'table' : 'cards';

  const search = h('input', {type: 'search', placeholder: 'batch, world, why…', value: query.q || '', 'aria-label': 'Search batches'});
  search.addEventListener('change', () => setQuery({...query, q: search.value.trim()}));
  const active = ['purpose', 'world', 'brain', 'q'].filter((k) => query[k]);

  main.replaceChildren(h('div', {class: 'lib'},
    h('aside', {},
      h('label', {class: 'f', style: {fontSize: '13px'}}, 'Search', search),
      chipGroup('Purpose', 'purposes', ['try', 'demo', 'balance', 'eval', 'distill'], 'purpose', query, PURPOSE_TIPS),
      chipGroup('World', 'worlds', worlds, 'world', query),
      chipGroup('Brains', 'brains', BRAINS, 'brain', query),
      lib.skipped ? h('p', {class: 'tiny muted'}, `${plural(lib.skipped, 'older folder')} in runs/ ${lib.skipped === 1 ? 'is' : 'are'} not shown: no batch.json.`) : null),
    h('main', {},
      h('div', {class: 'row', style: {justifyContent: 'space-between'}},
        h('h1', {class: 'h1'}, 'Library'),
        h('label', {class: 'row small', style: {gap: '8px'}}, 'Sort',
          h('select', {style: {width: 'auto'}, onchange: (e) => setQuery({...query, sort: e.target.value})},
            [['new', 'newest first'], ['old', 'oldest first'], ['name', 'by name']].map(([v, t]) => h('option', {value: v, selected: v === sort}, t))))),
      h('div', {class: 'row', style: {gap: '8px'}},
        h('span', {class: 'small'}, `${list.length} of ${plural(all.length, 'batch', 'batches')}`),
        active.map((k) => h('button', {class: 'chip on', onclick: () => setQuery({...query, [k]: ''})},
          `${k === 'q' ? 'search' : k}: ${query[k]}`, h('span', {'aria-hidden': 'true'}, ' ×'))),
        active.length ? h('button', {class: 'chip dash', onclick: () => setQuery({view: query.view, sort: query.sort})}, 'clear filters') : null,
        h('span', {class: 'seg', style: {marginLeft: 'auto'}},
          h('button', {class: 'btn', 'aria-pressed': String(view === 'cards'), onclick: () => setQuery({...query, view: ''})}, 'Cards'),
          h('button', {class: 'btn', 'aria-pressed': String(view === 'table'), onclick: () => setQuery({...query, view: 'table'})}, 'Table'))),
      !all.length ? h('div', {class: 'box'}, 'No batches in runs/ yet. Start one from ', h('a', {href: '#/worlds'}, 'Worlds'), '.')
        : !list.length ? h('div', {class: 'box'}, 'No batch matches these filters.')
        : view === 'table' ? table(list) : list.map(card))));
}
