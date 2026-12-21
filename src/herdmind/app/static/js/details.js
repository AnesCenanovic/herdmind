// Batch and run pages. Numbers come from each run's events (births and deaths per step)
// and meta.json; a batch's table is mean ± std over the seeds of each setup.

import {h, get, fmt, plural, brainsLine} from './core.js';
import {band, populationChart, sparkline, timeline, timelineKey, COLORS} from './charts.js';
import {thumb, metaLine} from './library.js';
import {setupFromRun} from './builder.js';
import {startLive} from './player.js';

const enc = encodeURIComponent;

function lawLine(laws) {
  const out = [['predation', laws.predation]];
  if (laws.predation !== 'always_kill') out.push(['pack bonus', `+${Math.round(laws.group_effect * 100)}% per wolf`]);
  out.push(['breeding', laws.breeding], ['disease', laws.disease]);
  return out;
}

function kv(pairs) {
  return h('dl', {class: 'kv'}, pairs.filter(Boolean).map(([k, v]) => [h('dt', {}, k), h('dd', {}, v)]));
}

function legend() {
  return h('div', {class: 'legend'},
    h('span', {}, h('i', {style: {background: COLORS.sheep}}), 'sheep'),
    h('span', {}, h('i', {style: {background: COLORS.wolf}}), 'wolves'));
}

function overridesList(overrides, prefix = '') {
  return Object.entries(overrides || {}).flatMap(([k, v]) =>
    v && typeof v === 'object' ? overridesList(v, `${prefix}${k}.`) : [`${prefix}${k}: ${v}`]);
}

function sumUsage(runs) {
  const total = {};
  for (const r of runs) {
    for (const [key, u] of Object.entries(r.usage || {})) {
      const t = (total[key] ||= {decisions: 0, cached: 0, requests: 0, cost_usd: 0});
      for (const f of Object.keys(t)) t[f] += u[f] || 0;
    }
  }
  return total;
}

export async function renderBatch(main, {args: [name]}) {
  main.append(h('div', {class: 'loading'}, 'Reading the batch…'));
  const d = await get(`batch/${enc(name)}`, {fresh: true});
  const b = d.batch;
  const runs = d.runs;
  const groups = Object.entries(Object.groupBy(runs, (r) => r.group));
  // The first run of each setup tells its brains' versions and its world.
  const firsts = await Promise.all(groups.map(([, rs]) => get(`run/${enc(name)}/${enc(rs[0].run)}`)));
  const first = firsts[0];
  const cfg = first?.config;
  const label = (rs) => rs[0].brain_label + (rs[0].variant ? ` · ~${rs[0].variant}` : '');

  const head = h('div', {class: 'row', style: {gap: '22px', alignItems: 'flex-end'}},
    thumb(b.name, b.runs[0], 5),
    h('div', {style: {flex: '1 1 520px', minWidth: 0, display: 'flex', flexDirection: 'column', gap: '8px'}},
      h('div', {class: 'row', style: {gap: '10px'}}, h('span', {class: `purpose ${b.purpose}`}, b.purpose),
        h('h1', {class: 'h1'}, b.name), h('span', {class: 'small muted'}, fmt.date(b.date))),
      h('p', {style: {fontSize: '17px'}}, b.why),
      h('p', {class: 'small muted'}, metaLine(b))),
    runs.length ? h('div', {class: 'row'},
      h('a', {class: 'btn go', href: `#/replay/${enc(name)}/${enc(runs[0].run)}`}, 'Watch replay'),
      h('a', {class: 'btn', href: `#/worlds?run=${enc(name)}/${enc(runs[0].run)}`}, 'Open as new world')) : null);

  const usage = sumUsage(runs);
  const boxes = h('div', {class: 'grid3'},
    cfg ? h('section', {class: 'box'}, h('h2', {}, `World · ${cfg.name}`),
      h('p', {class: 'small', style: {marginBottom: '10px'}}, cfg.description),
      kv([['grid', `${cfg.grid.width} × ${cfg.grid.height}`], ['steps', fmt.range(b.steps)],
        ['sheep', cfg.species.sheep.count], ['wolves', cfg.species.wolf.count], ...lawLine(cfg.laws),
        ['seeds', fmt.range(b.seeds)],
        ...b.variants.length ? [['variant', overridesList(first.meta.patch?.overrides).join(', ') || b.variants.join(', ')]] : []]),
      h('p', {style: {marginTop: '10px'}}, h('a', {class: 'small', href: `#/run/${enc(name)}/${enc(runs[0].run)}`}, 'All world numbers ›'))) : null,
    h('section', {class: 'box'}, h('h2', {}, 'Brains'),
      h('table', {class: 'st'}, h('tbody', {}, firsts.map((r) => Object.entries(r.meta.brains || {}).filter(([s], i, all) =>
        i === 0 || JSON.stringify(all[0][1]) !== JSON.stringify(r.meta.brains[s])).map(([s, br]) =>
        h('tr', {}, h('th', {}, br.brain, Object.keys(r.meta.brains).length > 1 && JSON.stringify(r.meta.brains.sheep) !== JSON.stringify(r.meta.brains.wolf) ? ` (${s})` : ''),
          h('td', {class: 'small'}, `${br.model_version} · ${br.profile} · ${br.params_hash || ''}`)))))),
      Object.entries(usage).map(([k, u]) => h('p', {class: 'tiny muted', style: {marginTop: '8px'}},
        `${k}: ${fmt.int(u.decisions)} decisions · ${fmt.int(u.cached)} cached · ${fmt.usd(u.cost_usd)}`))),
    h('section', {class: 'box chart'}, h('h2', {}, 'Population · all runs'),
      band(runs.map((r) => r.series)),
      h('p', {class: 'tiny muted'}, `all ${plural(runs.length, 'run')} · mean ± 1 std · sheep green, wolves ink`)));

  const metrics = [['sheep at end', 'sheep_end'], ['wolves at end', 'wolf_end'], ['sheep peak', 'sheep_peak'],
    ['wolf peak', 'wolf_peak'], ['sheep eaten', 'eaten'], ['starved', 'starved'], ['disease', 'disease'], ['births', 'births']];
  const cols = groups.map(([g, rs]) => [g, label(rs)]);
  const statsTable = h('section', {class: 'box'},
    h('h2', {}, `World stats · ${cols.length > 1 ? 'per setup' : 'mean ± std'}`),
    h('div', {style: {overflowX: 'auto'}}, h('table', {class: 'st'},
      h('thead', {}, h('tr', {}, h('th', {}, 'Metric'), cols.map(([, l]) => h('th', {}, l)))),
      h('tbody', {},
        metrics.map(([t, k]) => h('tr', {}, h('td', {}, t), cols.map(([g]) => h('td', {class: 'num'}, d.table[g] ? fmt.pm(d.table[g][k]) : '—')))),
        h('tr', {}, h('td', {}, 'both extinct'), cols.map(([g]) => h('td', {class: 'num'}, d.table[g] ? `${d.table[g].both_extinct} / ${d.table[g].seeds}` : '—'))),
        h('tr', {}, h('td', {}, 'seeds'), cols.map(([g]) => h('td', {class: 'num'}, d.table[g]?.seeds ?? 0)))))),
    cols.some(([g]) => (d.table[g]?.seeds ?? 0) < 5) ? h('p', {class: 'tiny muted', style: {marginTop: '8px'}}, 'Fewer than 5 seeds: a lead, not a finding.') : null);

  const byBrain = groups.length > 1 ? h('section', {class: 'box chart'},
    h('h2', {}, 'Population by setup · mean ± 1 std'),
    h('div', {class: 'grid3'}, groups.map(([, rs]) => h('div', {}, h('div', {class: 'small', style: {fontWeight: 800}}, label(rs)),
      band(rs.map((r) => r.series), {height: 160}))))) : null;

  const tiles = h('section', {style: {display: 'flex', flexDirection: 'column', gap: '16px'}},
    h('div', {class: 'row', style: {justifyContent: 'space-between'}}, h('h2', {class: 'h2', style: {margin: 0}}, `Runs · ${runs.length}`),
      h('span', {class: 'small muted'}, 'open a run for its own page and replay')),
    groups.map(([, rs], i) => h('div', {},
      h('h3', {class: 'px', style: {fontSize: '22px', marginBottom: '8px'}}, label(rs),
        h('span', {class: 'muted', style: {fontSize: '18px'}}, ` · ${Object.values(firsts[i].meta.brains || {})[0]?.model_version || ''}`)),
      h('div', {class: 'runs'}, rs.map((r) => {
        const st = r.stats;
        const cost = Object.values(r.usage || {}).reduce((a, u) => a + (u.cost_usd || 0), 0);
        const cached = Object.values(r.usage || {}).some((u) => u.decisions && u.cached === u.decisions);
        const extinct = [st.sheep_extinct !== null ? `sheep extinct ${st.sheep_extinct}` : null,
          st.wolf_extinct !== null ? `wolves ${st.wolf_extinct}` : null].filter(Boolean);
        return h('a', {class: 'run-tile', href: `#/run/${enc(name)}/${enc(r.run)}`},
          h('div', {class: 'row', style: {justifyContent: 'space-between'}}, h('b', {class: 'px', style: {fontSize: '22px'}}, `seed ${r.seed}`),
            h('span', {class: 'tiny muted'}, [Object.keys(r.usage || {}).length ? (cached ? 'cached · $0' : fmt.usd(cost)) : 'free', fmt.secs(r.duration_s)].join(' · '))),
          sparkline([r.series], {width: 200, height: 40}),
          h('div', {class: 'small'}, `end ${st.sheep_end} sheep · ${st.wolf_end} wolves`),
          r.status !== 'complete' ? h('span', {class: 'flag'}, r.status)
            : extinct.length ? h('span', {class: 'flag'}, extinct.join(' · ')) : h('span', {class: 'tiny muted'}, 'no extinction'));
      })))));

  main.replaceChildren(h('div', {class: 'page'},
    h('a', {class: 'crumb', href: '#/library'}, '‹ Library'), head, boxes, byBrain, statsTable, tiles));
}

export async function renderRun(main, {args: [batch, run]}) {
  main.append(h('div', {class: 'loading'}, 'Reading the run…'));
  const r = await get(`run/${enc(batch)}/${enc(run)}`, {fresh: true});
  const st = r.stats, m = r.meta;
  let step = r.steps;
  const chartBox = h('div', {class: 'chart'});
  const draw = () => chartBox.replaceChildren(
    h('div', {class: 'row', style: {justifyContent: 'space-between'}}, legend(), h('span', {class: 'tiny muted'}, `step ${step}`)),
    populationChart(r.series, {width: 1200, height: 250, step, onPick: (s) => { step = s; draw(); }}),
    timeline(r.series, {width: 1200, height: 64, step, onPick: (s) => { step = s; draw(); }}),
    h('div', {class: 'legend'}, 'deaths above:', timelineKey().slice(0, 3), timelineKey()[3]));
  draw();

  const brains = Object.entries(m.brains || {});
  const shared = brains.length > 1 && JSON.stringify(brains[0][1]) === JSON.stringify(brains[1][1]);
  const brainBox = h('section', {class: 'box'}, h('h2', {}, 'Brains'),
    (shared ? [['sheep and wolf', brains[0][1]]] : brains).map(([s, b]) => h('div', {style: {marginBottom: '10px'}},
      h('p', {}, h('b', {}, s), `: ${b.brain} · ${b.profile} · ${b.params_hash || ''}`),
      kv([['version', b.model_version], ...Object.entries(b.params || {}).filter(([k]) => !['endpoint', 'cache_dir'].includes(k))
        .map(([k, v]) => [k.replaceAll('_', ' '), typeof v === 'object' ? JSON.stringify(v) : String(v)])]))));
  const usageBox = h('section', {class: 'box'}, h('h2', {}, 'Usage'),
    Object.keys(r.usage || {}).length ? Object.entries(r.usage).map(([k, u]) => h('div', {style: {marginBottom: '8px'}},
      h('p', {class: 'small', style: {fontWeight: 800}}, k),
      kv([['decisions', fmt.int(u.decisions)], ['from cache', fmt.int(u.cached)], ['paid requests', fmt.int(u.requests)],
        ['cost', fmt.usd(u.cost_usd || 0)]]))) : h('p', {class: 'small muted'}, 'No paid or counted brain: nothing to report.'),
    kv([['wall time', fmt.secs(r.duration_s)]]));
  const prov = h('section', {class: 'box'}, h('h2', {}, 'Provenance'),
    kv([['commit', `${(m.commit || '').slice(0, 7)} · ${m.dirty ? 'uncommitted changes' : 'clean'}`],
      ['started', (m.started_utc || '').replace('T', ' ').replace('+00:00', ' UTC')],
      ['python', `${m.python || '?'} · mesa ${m.versions?.mesa || '?'}`],
      ['patch', m.patch ? `${m.patch.version}${overridesList(m.patch.overrides).length ? ' + ' + overridesList(m.patch.overrides).join(', ') : ''}` : '—'],
      ['folder', `runs/${batch}/${run}`]]));

  const live = async () => {
    try { if (await startLive(setupFromRun(r), r.variant)) location.hash = '#/live'; }
    catch (err) { alert(err.message); }
  };
  main.replaceChildren(h('div', {class: 'page'},
    h('p', {class: 'crumb'}, h('a', {href: '#/library'}, 'Library'), ' › ', h('a', {href: `#/batch/${enc(batch)}`}, batch), ` › seed ${r.seed}`),
    h('div', {class: 'row', style: {gap: '22px', alignItems: 'flex-end'}},
      thumb(batch, run, 5),
      h('div', {style: {flex: '1 1 520px', minWidth: 0, display: 'flex', flexDirection: 'column', gap: '8px'}},
        h('div', {class: 'row', style: {gap: '10px'}}, h('span', {class: `purpose ${batch.split('-')[1]}`}, batch.split('-')[1]),
          h('h1', {class: 'h1'}, run), h('span', {class: 'small muted'}, `${fmt.date(batch.slice(0, 4) + '-' + batch.slice(4, 6) + '-' + batch.slice(6, 8))} · ${fmt.secs(r.duration_s)}`)),
        h('p', {class: 'small muted'}, [r.world + (r.variant ? `~${r.variant}` : ''), brainsLine(r.brains), `seed ${r.seed}`,
          `world_seed ${r.world_seed}`, `${r.steps} steps`, r.status].join(' · '))),
      h('div', {class: 'row'},
        h('a', {class: 'btn go', href: `#/replay/${enc(batch)}/${enc(run)}`}, 'Replay'),
        h('button', {class: 'btn', onclick: live}, 'Run again live'),
        h('a', {class: 'btn', href: `#/worlds?run=${enc(batch)}/${enc(run)}`}, 'Open as new world'))),
    h('div', {class: 'tiles'},
      h('div', {class: 'tile'}, h('b', {}, `${st.sheep_end} · ${st.wolf_end}`), h('span', {}, 'sheep · wolves at the end')),
      h('div', {class: 'tile'}, h('b', {}, st.sheep_peak), h('span', {}, `sheep peak, step ${st.sheep_peak_step}`)),
      h('div', {class: 'tile'}, h('b', {}, st.wolf_peak), h('span', {}, `wolf peak, step ${st.wolf_peak_step}`)),
      h('div', {class: 'tile'}, h('b', {}, fmt.int(st.eaten)), h('span', {}, 'sheep eaten')),
      h('div', {class: 'tile'}, h('b', {}, `${fmt.int(st.starved)} · ${fmt.int(st.disease)}`), h('span', {}, 'starved · disease')),
      h('div', {class: 'tile'}, h('b', {}, fmt.int(st.births)), h('span', {}, 'births after the start'))),
    st.sheep_extinct !== null || st.wolf_extinct !== null ? h('p', {class: 'flag', style: {alignSelf: 'flex-start'}},
      [st.sheep_extinct !== null ? `sheep extinct at step ${st.sheep_extinct}` : null, st.wolf_extinct !== null ? `wolves extinct at step ${st.wolf_extinct}` : null].filter(Boolean).join(' · ')) : null,
    h('section', {class: 'box'}, chartBox),
    h('div', {class: 'grid3'}, brainBox, usageBox, prov),
    h('details', {class: 'box'}, h('summary', {class: 'px', style: {fontSize: '24px', cursor: 'pointer'}}, 'World numbers'),
      h('pre', {class: 'small', style: {whiteSpace: 'pre-wrap', margin: '12px 0 0'}}, JSON.stringify(r.config, null, 2)))));
}
