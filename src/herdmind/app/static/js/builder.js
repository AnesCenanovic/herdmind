// The world builder: pick a world (or a catalogue setup, or a saved variant), change any
// number, pick brains and seeds, then run it live, run a batch, or save a variant.
// Only the numbers that differ from the world are sent, as overrides; the server never
// writes configs/*.yaml. The form is built from the spec's dataclasses (``schema``), so a
// new world number shows up here by itself.

import {h, svg, get, post, forget, ApiError, debounce, errorBox} from './core.js';
import {drawBoard} from './draw.js';
import {startLive} from './player.js';

const SPECIES = ['sheep', 'wolf'];
const RUN_KEYS = new Set(['name', 'description', 'steps', 'seed', 'world_seed', 'brains']);
const LAW_FAMILIES = ['predation', 'breeding', 'disease', 'metabolism', 'grazing'];
const clone = (x) => JSON.parse(JSON.stringify(x));
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);

export function setupFromRun(r) {
  return {base: r.world, overrides: r.meta.patch?.overrides || {}, brains: r.brains,
    seed: r.seed, world_seed: r.world_seed, steps: r.steps};
}

function merge(into, over) {
  for (const [k, v] of Object.entries(over || {})) {
    if (v && typeof v === 'object' && !Array.isArray(v) && into[k] && typeof into[k] === 'object') merge(into[k], v);
    else into[k] = v;
  }
  return into;
}

// The world numbers that differ from the preset, nested as in the YAML.
function overrides(values, preset) {
  const out = {};
  for (const [k, v] of Object.entries(values)) {
    if (RUN_KEYS.has(k) || same(v, preset[k])) continue;
    if (v && typeof v === 'object' && preset[k] && typeof preset[k] === 'object') {
      const inner = overrides(v, preset[k]);
      if (Object.keys(inner).length) out[k] = inner;
    } else out[k] = v;
  }
  return out;
}

function changes(over, preset, prefix = '') {
  return Object.entries(over).flatMap(([k, v]) => v && typeof v === 'object'
    ? changes(v, preset?.[k] || {}, `${prefix}${k} `)
    : [`${prefix}${k} ${preset?.[k] ?? 'none'} → ${v ?? 'none'}`]);
}

const kebab = (s) => s.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
const dice = () => Math.floor(Math.random() * 1000);

export async function render(main, {query}) {
  main.append(h('div', {class: 'loading'}, 'Reading configs/…'));
  let data = await get('worlds', {fresh: true});
  const st = {
    base: 'islands', values: null, brains: {sheep: {brain: 'rules', profile: 'default'}, wolf: {brain: 'rules', profile: 'default'}},
    shared: true, seed: 0, world_seed: 0, steps: 500, seeds: 5, name: '', why: '', from: '', error: '',
  };
  const preset = () => data.worlds[st.base];

  function load(base, {over = {}, brains = null, seed = null, world_seed = null, steps = null, name = '', from = ''} = {}) {
    if (!data.worlds[base]) throw new Error(`No current world named ${base}: it may have been retired.`);
    st.base = base;
    st.values = merge(clone(data.worlds[base]), over);
    const b = brains || Object.fromEntries(SPECIES.map((s) => {
      const v = data.worlds[base].brains[s];
      return [s, typeof v === 'string' ? {brain: v, profile: 'default'} : {brain: v.brain, profile: v.profile || 'default'}];
    }));
    st.brains = clone(b);
    st.shared = same(b.sheep, b.wolf);
    st.seed = seed ?? data.worlds[base].seed;
    st.world_seed = world_seed ?? data.worlds[base].world_seed;
    st.steps = steps ?? data.worlds[base].steps;
    st.name = name; st.from = from;
  }

  if (query.run) {
    const [b, r] = query.run.split('/');
    const detail = await get(`run/${encodeURIComponent(b)}/${encodeURIComponent(r)}`);
    const s = setupFromRun(detail);
    load(s.base, {over: s.overrides, brains: s.brains, seed: s.seed, world_seed: s.world_seed, steps: s.steps, name: detail.variant, from: `${b}/${r}`});
  } else if (query.variant) {
    const v = data.variants.find((x) => x.name === query.variant);
    load(v?.world || 'islands', {over: v?.overrides, name: query.variant});
  } else if (query.setup && data.catalogue[query.setup]) {
    const c = data.catalogue[query.setup];
    load(c.world, {brains: brainsOf(c.brains), steps: c.steps});
    st.seeds = c.seeds;
  } else load(data.worlds.islands ? 'islands' : Object.keys(data.worlds)[0]);

  function brainsOf(map) {
    return Object.fromEntries(SPECIES.map((s) => {
      const [brain, profile = 'default'] = String(map[s]).split(':');
      return [s, {brain, profile}];
    }));
  }

  const setup = () => ({base: st.base, overrides: overrides(st.values, preset()), brains: clone(st.brains),
    seed: st.seed, world_seed: st.world_seed, steps: st.steps});

  // --- the three columns ---
  const aside = h('aside');
  const mid = h('section', {class: 'mid'});
  const form = h('section', {class: 'box form'});
  const acts = h('section', {class: 'acts', 'aria-label': 'Run this world'});  // stays at the bottom of the screen
  main.replaceChildren(h('div', {class: 'wb'}, aside, mid, form, acts));

  function drawAside() {
    const item = (cur, label, note, onclick) => h('button', {class: 'item', 'aria-current': cur ? 'true' : null, onclick}, h('span', {}, label), h('small', {}, note));
    const o = overrides(st.values, preset());
    aside.replaceChildren(
      h('section', {class: 'box'}, h('div', {class: 'row', style: {justifyContent: 'space-between', marginBottom: '8px'}},
        h('h2', {class: 'h2', style: {margin: 0}}, 'Worlds'), h('a', {class: 'q', href: '#/guide/worlds', 'aria-label': 'What are the worlds?'}, '?')),
      Object.entries(data.worlds).map(([n, w]) => item(st.base === n && !st.name && !Object.keys(o).length, n,
        `${w.grid.width}×${w.grid.height} · ${w.laws.predation.replace('_', ' ')}`, () => { load(n); drawAll(); }))),
      h('section', {class: 'box'}, h('h2', {class: 'h2', style: {marginBottom: '2px'}}, 'Quick start'),
        h('p', {class: 'tiny muted', style: {marginBottom: '6px'}}, 'ready-made: world, brains, seeds × steps'),
        Object.entries(data.catalogue).map(([n, c]) => item(false, n, `${Object.values(c.brains)[0].split(':')[0]} · ${c.seeds}×${c.steps}`, () => {
          load(c.world, {brains: brainsOf(c.brains), steps: c.steps}); st.seeds = c.seeds; st.why = c.about; drawAll();
        }))),
      h('section', {class: 'box'}, h('h2', {class: 'h2', style: {marginBottom: '2px'}}, 'Your variants'),
        h('p', {class: 'tiny muted', style: {marginBottom: '6px'}}, 'configs/local/variants'),
        data.variants.length ? data.variants.map((v) => item(st.name === v.name, v.name, v.world || 'any world', () => {
          load(v.world && data.worlds[v.world] ? v.world : st.base, {over: v.overrides, name: v.name}); drawAll();
        })) : h('p', {class: 'small muted'}, 'None yet: change a number and save.')));
  }

  const mapBox = h('div', {class: 'box', style: {lineHeight: 0, padding: '12px'}});
  const diffLine = h('p', {class: 'small'});
  const errLine = h('div');  // in the bar: an error disables the run buttons, so it shows next to them
  const jobBox = h('div');
  const runLiveBtn = h('button', {class: 'btn go', style: {flex: 1}, onclick: () => runLive()}, 'Run live');
  const runBatchBtn = h('button', {class: 'btn', style: {flex: 1}, onclick: () => runBatch()});
  const saveBtn = h('button', {class: 'btn', style: {flex: 1}, onclick: () => saveVariant()}, 'Save variant');

  acts.append(errLine, jobBox, h('div', {class: 'row', style: {flexWrap: 'nowrap'}}, runLiveBtn, runBatchBtn, saveBtn));

  function drawMid() {
    const nameIn = h('input', {value: st.name, placeholder: 'e.g. wolves40', class: 'px', style: {fontSize: '24px'}, 'aria-label': 'Variant name'});
    nameIn.addEventListener('input', () => { st.name = nameIn.value; drawDiff(); });
    nameIn.addEventListener('change', () => { st.name = kebab(nameIn.value); nameIn.value = st.name; drawDiff(); });
    const whyIn = h('input', {value: st.why, placeholder: 'what this run is for', 'aria-label': 'Why'});
    whyIn.addEventListener('input', () => { st.why = whyIn.value; });
    mid.replaceChildren(
      h('div', {class: 'box', style: {display: 'flex', flexDirection: 'column', gap: '10px'}},
        h('label', {class: 'f'}, `Name · ${st.base}~name, if any number changes`, nameIn),
        h('label', {class: 'f'}, 'Why · shown in the library', whyIn),
        h('p', {class: 'tiny muted'}, `${new Date().toLocaleDateString('en-GB', {day: 'numeric', month: 'short', year: 'numeric'})} · from ${st.from || st.base}`)),
      mapBox, diffLine);
    drawDiff();
  }

  function drawDiff() {
    const o = overrides(st.values, preset());
    const list = changes(o, preset());
    diffLine.replaceChildren(list.length ? [h('span', {class: 'muted'}, `Changed from ${st.base}: `), h('b', {}, list.join(', '))]
      : h('span', {class: 'muted'}, `The ${st.base} world as it is in patch ${data.patch}: a current-patch run.`));
    runBatchBtn.textContent = `Run ${st.seeds} seed${st.seeds === 1 ? '' : 's'}`;
    saveBtn.disabled = !list.length;
    for (const b of [runLiveBtn, runBatchBtn]) b.disabled = Boolean(st.error);
  }

  const preview = debounce(async () => {
    try {
      const board = await post('preview', setup());
      st.error = '';
      errLine.replaceChildren();
      const c = drawBoard(board, st.values.grid.width, st.values.grid.height);
      c.style.width = '100%';
      mapBox.replaceChildren(c);
    } catch (err) {
      st.error = err.message;
      errLine.replaceChildren(errorBox(err));
    }
    drawDiff();
  }, 250);

  // --- the form ---
  function field(path, kind, nullable, label = path.at(-1)) {
    const get_ = (obj) => path.reduce((o, k) => o?.[k], obj);
    const value = get_(st.values), base = get_(preset());
    let input;
    if (kind === 'bool') {
      input = h('input', {type: 'checkbox', checked: Boolean(value)});
      input.addEventListener('change', () => set(input.checked ? true : (nullable ? null : false)));
      return h('label', {class: 'row small', style: {gap: '8px', alignSelf: 'end', minHeight: '38px'}}, input, label.replaceAll('_', ' '));
    }
    input = h('input', {value: value ?? '', placeholder: nullable ? 'none' : '', 'aria-label': label,
      inputmode: kind === 'str' ? null : 'decimal', class: same(value, base) ? null : 'changed'});
    input.addEventListener('input', () => {
      const raw = input.value.trim();
      let v = raw;
      if (kind !== 'str') {
        if (raw === '') v = nullable ? null : undefined;
        else if (kind === 'int') v = /^-?\d+$/.test(raw) ? Number(raw) : undefined;
        else v = Number.isFinite(Number(raw)) ? Number(raw) : undefined;
      }
      if (v === undefined) { input.setAttribute('aria-invalid', 'true'); return; }
      input.removeAttribute('aria-invalid');
      set(v);
      input.classList.toggle('changed', !same(v, base));
    });
    function set(v) {
      let o = st.values;
      for (const k of path.slice(0, -1)) o = o[k];
      o[path.at(-1)] = v;
      drawDiff(); drawAside(); preview();
    }
    return kind === 'str' && path[0] === 'species' ? input : h('label', {class: 'f'}, label.replaceAll('_', ' '), input);
  }

  function group(title, note, body, open = true) {
    return h('details', {class: 'grp', open}, h('summary', {}, title, h('small', {}, note)), body);
  }

  function drawForm() {
    const v = st.values;
    const lawNeeds = new Set(LAW_FAMILIES.flatMap((f) => data.laws[f][v.laws[f]] || []));
    const allNeeds = new Set(LAW_FAMILIES.flatMap((f) => Object.values(data.laws[f]).flat()));
    const select = (options, value, onchange, label) => {
      const s = h('select', {'aria-label': label}, options.map((o) => h('option', {value: o, selected: o === value}, o)));
      s.addEventListener('change', () => onchange(s.value));
      return s;
    };

    // Brains: one for both species, or one each; a profile per brain.
    const brainRow = (who, choice) => [
      h('div', {class: 'small', style: {fontWeight: 800}}, who),
      h('label', {class: 'f'}, 'brain', select(Object.keys(data.brains), choice.brain, (b) => {
        const profile = Object.keys(data.brains[b])[0];
        for (const s of (who === 'both' ? SPECIES : [who])) st.brains[s] = {brain: b, profile};
        drawForm(); preview();
      }, `${who} brain`)),
      h('label', {class: 'f'}, 'profile', select(Object.keys(data.brains[choice.brain] || {}), choice.profile, (p) => {
        for (const s of (who === 'both' ? SPECIES : [who])) st.brains[s].profile = p;
        drawForm();
      }, `${who} profile`))];
    const paid = SPECIES.filter((s) => data.paid.includes(`${st.brains[s].brain}@${st.brains[s].profile}`));
    const brains = group('Brains', st.shared ? 'one for both' : 'per species', h('div', {},
      h('label', {class: 'f', style: {maxWidth: '260px', marginBottom: '10px'}}, 'Brains for',
        select(['both species', 'each species'], st.shared ? 'both species' : 'each species', (m) => {
          st.shared = m === 'both species';
          if (st.shared) st.brains.wolf = clone(st.brains.sheep);
          drawForm();
        }, 'Brains for')),
      h('div', {class: 'sp', style: {gridTemplateColumns: '70px 1fr 1fr'}},
        st.shared ? brainRow('both', st.brains.sheep) : SPECIES.flatMap((s) => brainRow(s, st.brains[s]))),
      paid.length ? h('p', {class: 'tiny', style: {color: 'var(--accent)', fontWeight: 800}},
        `${[...new Set(paid.map((s) => st.brains[s].brain))].join(', ')} calls a paid API: the app asks before every run.`) : null));

    const num = (label, key, help) => {
      const i = h('input', {value: st[key], inputmode: 'numeric', 'aria-label': label});
      i.addEventListener('input', () => {
        const n = Number.parseInt(i.value, 10);
        if (Number.isNaN(n) || n < (key === 'steps' || key === 'seeds' ? 1 : 0)) { i.setAttribute('aria-invalid', 'true'); return; }
        i.removeAttribute('aria-invalid');
        st[key] = n; drawDiff(); if (key === 'world_seed') preview();
      });
      const parts = [i];
      if (help === 'dice') {
        parts.push(h('button', {class: 'btn dice', 'aria-label': `Random ${label}`, onclick: () => { st[key] = dice(); i.value = st[key]; drawDiff(); preview(); }},
          svg('svg', {viewBox: '0 0 9 9', width: 18, height: 18, 'shape-rendering': 'crispEdges', 'aria-hidden': 'true'},
            svg('path', {d: 'M0 0h9v9h-9z', fill: '#3d3550'}), svg('path', {d: 'M1 1h7v7h-7z', fill: '#fffaf0'}),
            svg('path', {d: 'M2 2h1v1h-1zM6 2h1v1h-1zM4 4h1v1h-1zM2 6h1v1h-1zM6 6h1v1h-1z', fill: '#3d3550'}))));
      }
      return h('label', {class: 'f'}, label, h('span', {class: 'row', style: {gap: '4px', flexWrap: 'nowrap'}}, parts));
    };
    const run = group('Run', 'seeds · steps', h('div', {class: 'fields'},
      num('world_seed · the map', 'world_seed', 'dice'), num('seed · everything after', 'seed', 'dice'), num('steps', 'steps'),
      num('seeds in a batch', 'seeds'),
      h('p', {class: 'tiny muted', style: {gridColumn: 'span 2', alignSelf: 'end'}}, 'A batch runs seeds 0 to N−1, each with its own map, as sweep.py does.')));

    const lawFields = data.schema.laws.filter((f) => !LAW_FAMILIES.includes(f.key) && (!allNeeds.has(f.key) || lawNeeds.has(f.key)));
    const laws = group('Laws', LAW_FAMILIES.map((f) => v.laws[f]).join(' · '), h('div', {class: 'fields'},
      LAW_FAMILIES.map((f) => h('label', {class: 'f'}, f, select(Object.keys(data.laws[f]), v.laws[f], (k) => {
        v.laws[f] = k;
        for (const need of data.laws[f][k]) if (v.laws[need] === null || v.laws[need] === undefined) v.laws[need] = preset().laws[need] ?? null;
        drawForm(); drawDiff(); drawAside(); preview();
      }, f))),
      lawFields.map((f) => field(['laws', f.key], f.type, f.nullable)),
      field(['fair_diagonals'], 'bool', true, 'fair diagonals')));

    const grid = group('Grid', `${v.grid.width} × ${v.grid.height} · grass`, h('div', {class: 'fields'},
      data.schema.grid.map((f) => field(['grid', f.key], f.type, f.nullable))));
    const layout = group('Layout', v.layout ? 'ridges · islands · start groups' : 'scattered start', v.layout
      ? h('div', {class: 'fields'}, data.schema.layout.map((f) => field(['layout', f.key], f.type, f.nullable)))
      : h('p', {class: 'small muted', style: {paddingBottom: '12px'}}, 'This world scatters grass and animals at random; it has no generated map to change.'), Boolean(v.layout));
    const species = group('Species', 'starting numbers · goals', h('div', {class: 'sp'},
      h('span'), h('b', {}, 'sheep'), h('b', {}, 'wolf'),
      data.schema.species.map((f) => [h('span', {}, f.key.replaceAll('_', ' ')),
        ...SPECIES.map((s) => field(['species', s, f.key], f.type, f.nullable, `${s} ${f.key}`))])));

    form.replaceChildren(brains, run, laws, grid, layout, species);
  }

  function drawAll() { drawAside(); drawMid(); drawForm(); preview(); }
  drawAll();

  // --- actions ---
  const savedVariant = () => {
    const o = overrides(st.values, preset());
    if (!Object.keys(o).length) return '';
    const v = data.variants.find((x) => x.name === st.name);
    return v && same(v.overrides, o) ? v.name : null;  // null: changed numbers not saved as this name
  };

  async function refresh() { forget('worlds'); data = await get('worlds', {fresh: true}); drawAside(); }

  async function saveVariant() {
    if (!st.name) { alert('Give the variant a name first (letters, digits and dashes).'); return false; }
    const body = {name: st.name, setup: setup()};
    try { await post('variants', body); }
    catch (err) {
      if (!/exists/.test(err.message)) { alert(err.message); return false; }
      if (!confirm(`A variant named ${st.name} exists. Replace it with these numbers?`)) return false;
      try { await post('variants', {...body, overwrite: true}); } catch (e) { alert(e.message); return false; }
    }
    await refresh();
    return true;
  }

  async function runLive() {
    try { if (await startLive(setup(), savedVariant() || '')) location.hash = '#/live'; }
    catch (err) { alert(err.message); }
  }

  async function runBatch() {
    if (!st.why.trim()) { alert('Say why this batch exists: it is shown in the library.'); mid.querySelector('input[aria-label=Why]')?.focus(); return; }
    let variant = savedVariant();
    if (variant === null) {
      if (!confirm(`A batch runs saved numbers only. Save these changes as the variant "${st.name || '?'}" first?`)) return;
      if (!(await saveVariant())) return;
      variant = st.name;
    }
    const slug = kebab([st.base, variant, st.shared ? st.brains.sheep.brain : `${st.brains.sheep.brain}-${st.brains.wolf.brain}`].filter(Boolean).join('-'));
    const body = {setup: setup(), seeds: st.seeds, slug, why: st.why, variant};
    try {
      try { await post('jobs', body); }
      catch (err) {
        if (!(err instanceof ApiError) || !err.body?.paid) throw err;
        if (!confirm(`${err.message}: every decision costs money, up to the profile's cap per run, for each of ${st.seeds} runs. Start anyway?`)) return;
        await post('jobs', {...body, paid: true});
      }
      watchJobs();
    } catch (err) { alert(err.message); }
  }

  let timer = null;
  async function watchJobs() {
    clearTimeout(timer);
    const jobs = await get('jobs', {fresh: true}).catch(() => []);
    const j = jobs[0];
    if (!j) { jobBox.replaceChildren(); return; }
    const link = h('a', {href: `#/batch/${encodeURIComponent(j.batch)}`}, j.batch);
    jobBox.replaceChildren(h('div', {class: 'job', role: 'status'},
      j.status === 'running' ? ['Running ', link, ` · ${j.done} of ${j.runs} runs done`]
        : j.status === 'complete' ? ['Done: ', link, ` · ${j.runs} runs`]
        : [h('b', {}, 'Failed: '), link, ` · ${j.error}`]));
    if (j.status === 'running') timer = setTimeout(watchJobs, 2000);
  }
  watchJobs();
  return () => clearTimeout(timer);
}
