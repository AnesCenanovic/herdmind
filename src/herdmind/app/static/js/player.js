// The run screen, live or replayed. Frame s is board s with the decisions of step s + 1
// (``plots/replay.py``): hovering an animal shows the odds its brain gave for its next
// move, and the rolled move is the one the next frame shows it making.
// Hover an animal to look, click to follow it (with a trail of its last moves).

import {h, get, post, fmt, ApiError} from './core.js';
import {CELL, drawGround, drawAnimal, groundKinds, kindOf, diamond, spriteEl} from './draw.js';
import {populationChart, timeline, timelineKey, COLORS} from './charts.js';

const enc = encodeURIComponent;
const SPEEDS = {'1×': 250, '2×': 120, '5×': 40};  // ms per step
const TRAIL = 8;
const NAMES = ['sheep', 'wolf'];

function icon(kind) {
  const ns = 'http://www.w3.org/2000/svg';
  const s = document.createElementNS(ns, 'svg');
  s.setAttribute('viewBox', '0 0 7 7'); s.setAttribute('aria-hidden', 'true'); s.setAttribute('shape-rendering', 'crispEdges');
  const p = document.createElementNS(ns, 'path');
  p.setAttribute('d', kind === 'play' ? 'M1 0h2v1h1v1h1v1h1v1h-1v1h-1v1h-1v1h-2z' : 'M1 0h2v7h-2zM4 0h2v7h-2z');
  p.setAttribute('fill', '#2e2740');
  s.append(p);
  return s;
}

// Ask before a paid brain spends money; true if the live run started.
export async function startLive(setup, variant = '') {
  try {
    await post('live/start', {setup, variant});
    return true;
  } catch (err) {
    if (!(err instanceof ApiError) || !err.body?.paid) throw err;
    if (!confirm(`${err.message}: every decision costs money, up to the profile's cap per run. Start anyway?`)) return false;
    await post('live/start', {setup, variant, paid: true});
    return true;
  }
}

function eventText(e) {
  const who = `${e.species} ${e.agent_id}`;
  if (e.kind === 'birth') return e.other_id >= 0 ? `${who} born to ${e.species} ${e.other_id}` : `${who} placed`;
  if (e.cause === 'eaten') return `${who} eaten by wolf ${e.other_id}`;
  if (e.cause === 'starved') return `${who} starved`;
  return `${who} died of disease`;
}

function eventClass(e) {
  return e.kind === 'birth' ? 'ev' : e.cause === 'eaten' ? 'ev death' : `ev ${e.cause}`;
}

// The whole state of one screen; live and replay differ only in where frames come from.
class Player {
  constructor(main, data, {mode, tags, title, batchLink, brains, perceptionUrl}) {
    Object.assign(this, {main, data, mode, tags, title, batchLink, brains, perceptionUrl});
    this.frames = data.steps;
    this.world = data.world;
    this.labels = data.labels;
    this.at = mode === 'live' ? this.frames.length - 1 : 0;
    this.focus = null;  // {id, follow}
    this.playing = false;
    this.speed = '1×';
    this.born = {};
    this.series = {sheep: [], wolf: [], births: [], deaths: {eaten: [], starved: [], disease: []}};
    this.frames.forEach((f) => this.count(f));
    this.groundCache = {step: -1, canvas: null};
    this.texts = new Map();
    this.build();
    this.drawPlay();
    this.show(this.at);
  }

  get total() { return this.data.total_steps; }
  get done() { return this.mode === 'replay' || this.frames.length > this.total; }

  count(f) {
    const s = this.series;
    s.sheep.push(f.animals.filter((a) => a[1] === 0).length);
    s.wolf.push(f.animals.filter((a) => a[1] === 1).length);
    let births = 0; const d = {eaten: 0, starved: 0, disease: 0};
    for (const e of f.events) {
      if (e.kind === 'birth') { this.born[e.agent_id] = e.step; if (e.step > 0) births++; }
      else if (d[e.cause] !== undefined) d[e.cause]++;
    }
    s.births.push(births);
    for (const k of Object.keys(d)) s.deaths[k].push(d[k]);
  }

  build() {
    const W = this.world.width, H = this.world.height;
    this.canvas = h('canvas', {width: W * CELL, height: H * CELL, role: 'img', 'aria-label': 'The map: hover an animal to look, click to follow it'});
    this.bubble = h('div', {class: 'bubble', hidden: true});
    this.canvas.addEventListener('mousemove', (e) => this.hover(e));
    this.canvas.addEventListener('mouseleave', () => { if (this.focus && !this.focus.follow) { this.focus = null; this.render(); } });
    this.canvas.addEventListener('click', (e) => this.click(e));
    this.counter = h('span', {class: 'counter'});
    this.tl = h('div', {class: 'chart'});
    this.tiles = h('div', {style: {display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '12px'}});
    this.chart = h('div', {class: 'box chart'});
    this.events = h('div', {class: 'box'});
    this.panel = h('div', {class: 'box'});
    this.playBtn = h('button', {class: 'btn go', onclick: () => this.toggle()});
    const speeds = h('span', {class: 'seg'}, Object.keys(SPEEDS).map((k) => h('button', {
      class: 'btn', 'aria-pressed': String(k === this.speed),
      onclick: (e) => { this.speed = k; speeds.querySelectorAll('button').forEach((b) => b.setAttribute('aria-pressed', String(b === e.currentTarget))); },
    }, k)));
    const controls = this.mode === 'live'
      ? [this.playBtn, h('button', {class: 'btn', onclick: () => this.next()}, 'Step'),
        h('button', {class: 'btn', onclick: () => this.restart()}, 'Restart'), speeds, this.counter]
      : [h('button', {class: 'btn', 'aria-label': 'Back one step', onclick: () => this.show(this.at - 1)}, '‹'), this.playBtn,
        h('button', {class: 'btn', 'aria-label': 'Forward one step', onclick: () => this.next()}, '›'), speeds,
        h('button', {class: 'btn', onclick: () => this.nextKill()}, 'Next kill'), this.counter];
    this.main.replaceChildren(h('div', {class: 'run'},
      h('div', {class: 'run-top'},
        h('span', {class: `badge ${this.mode}`}, this.mode.toUpperCase()),
        h('h1', {class: 'h1', style: {fontSize: '34px'}}, this.title), this.batchLink,
        h('div', {class: 'tags'}, this.tags.map((t) => h('span', {class: 'chip tag'}, t)))),
      h('div', {class: 'run-body'},
        h('section', {class: 'box run-map'},
          h('div', {class: 'mapwrap'}, this.canvas, this.bubble),
          h('div', {class: 'row'}, controls),
          this.tl,
          h('div', {class: 'legend'}, 'deaths above:', timelineKey().slice(0, 3), timelineKey()[3],
            h('span', {style: {marginLeft: 'auto'}}, 'click: jump there · space: play · ← →: step'))),
        h('div', {class: 'run-side'}, this.tiles, this.chart, this.events, this.panel))));
    this.keys = (e) => {
      if (['INPUT', 'SELECT', 'TEXTAREA'].includes(document.activeElement?.tagName)) return;
      if (e.key === ' ') { e.preventDefault(); this.toggle(); }
      else if (e.key === 'ArrowRight') this.next();
      else if (e.key === 'ArrowLeft' && this.mode === 'replay') this.show(this.at - 1);
      else if (e.key === 'Escape' && this.focus) { this.focus = null; this.render(); }
    };
    document.addEventListener('keydown', this.keys);
  }

  frame() { return this.frames[this.at]; }

  show(i, {quiet = false} = {}) {
    this.at = Math.max(0, Math.min(this.frames.length - 1, i));
    this.render();
    if (!quiet) this.side();
  }

  async next() {
    if (this.at < this.frames.length - 1) { this.show(this.at + 1); return true; }
    if (this.mode !== 'live' || this.done) { this.stop(); return false; }
    if (this.fetching) return false;
    this.fetching = true;
    try {
      const r = await post('live/step', {});
      if (r.frame) { this.frames.push(r.frame); this.count(r.frame); this.show(this.frames.length - 1); }
      if (r.done && !r.frame) this.stop();
      return Boolean(r.frame);
    } catch (err) { this.stop(); alert(err.message); return false; }
    finally { this.fetching = false; }
  }

  toggle() { this.playing ? this.stop() : this.play(); }

  async play() {
    if (this.mode === 'replay' && this.at >= this.frames.length - 1) this.show(0);
    this.playing = true; this.drawPlay();
    while (this.playing) {
      const t = performance.now();
      if (!(await this.next())) break;
      await new Promise((r) => setTimeout(r, Math.max(0, SPEEDS[this.speed] - (performance.now() - t))));
    }
    this.stop();
  }

  stop() { this.playing = false; this.drawPlay(); }

  drawPlay() {
    this.playBtn.replaceChildren(icon(this.playing ? 'pause' : 'play'), this.playing ? 'Pause' : 'Play');
  }

  nextKill() {
    const i = this.frames.findIndex((f, k) => k > this.at && f.events.some((e) => e.cause === 'eaten'));
    if (i >= 0) this.show(i);
  }

  async restart() {
    this.stop();
    const setup = this.data.setup;
    if (!setup) return;
    try {
      if (!(await startLive(setup.setup, setup.variant))) return;
      this.destroy();
      window.dispatchEvent(new HashChangeEvent('hashchange'));  // the router draws the new run
    }
    catch (err) { alert(err.message); }
  }

  cellAt(e) {
    const r = this.canvas.getBoundingClientRect();
    const scale = this.canvas.width / r.width;
    return [Math.floor(((e.clientX - r.left) * scale) / CELL), Math.floor(((e.clientY - r.top) * scale) / CELL)];
  }

  animalAt(e) {
    const [x, y] = this.cellAt(e);
    return this.frame().animals.find((a) => a[2] === x && a[3] === y);
  }

  hover(e) {
    if (this.focus?.follow) return;
    const a = this.animalAt(e);
    const id = a ? a[0] : null;
    if ((this.focus?.id ?? null) === id) return;
    this.focus = id === null ? null : {id, follow: false};
    this.render(); this.drawPanel();
  }

  click(e) {
    const a = this.animalAt(e);
    if (!a) { if (this.focus?.follow) { this.focus = null; this.render(); this.drawPanel(); } return; }
    this.focus = {id: a[0], follow: true};
    this.render(); this.drawPanel();
  }

  decision(id) {
    const d = this.frame().decisions.find((x) => x[0] === id);
    if (!d) return null;
    const [, opts, probs, chosen] = d;
    return {options: opts.map((o, i) => ({label: this.labels[o], p: probs[i], rolled: o === chosen}))
      .sort((a, b) => b.p - a.p), chosen: this.labels[chosen]};
  }

  ground() {
    if (this.groundCache.step === this.at) return this.groundCache.canvas;
    const f = this.frame();
    const c = this.groundCache.canvas || document.createElement('canvas');
    c.width = this.canvas.width; c.height = this.canvas.height;
    drawGround(c.getContext('2d'), groundKinds(f.grass, this.data.rock, this.data.max_bites, this.world.barren));
    this.groundCache = {step: this.at, canvas: c};
    return c;
  }

  render() {
    const f = this.frame();
    const ctx = this.canvas.getContext('2d');
    const W = this.world.width, H = this.world.height;
    ctx.drawImage(this.ground(), 0, 0);
    const me = this.focus && f.animals.find((a) => a[0] === this.focus.id);
    if (me) {
      const sp = NAMES[me[1]];
      const hear = this.world.hearing[sp];
      if (hear) { ctx.fillStyle = '#fffaf026'; for (const [x, y] of diamond(me[2], me[3], hear, W, H)) ctx.fillRect(x * CELL, y * CELL, CELL, CELL); }
      ctx.fillStyle = '#fffaf059';
      for (const [x, y] of diamond(me[2], me[3], this.world.vision[sp], W, H)) ctx.fillRect(x * CELL, y * CELL, CELL, CELL);
      if (this.focus.follow) {
        ctx.fillStyle = COLORS.eaten;
        for (let k = 1; k <= TRAIL && this.at - k >= 0; k++) {
          const past = this.frames[this.at - k].animals.find((a) => a[0] === me[0]);
          if (past) ctx.fillRect(past[2] * CELL + 9, past[3] * CELL + 9, 6, 6);
        }
      }
    }
    for (const [id, sp, x, y] of f.animals) drawAnimal(ctx, kindOf(sp, this.born[id], f.step), x, y);
    if (me) {
      ctx.strokeStyle = COLORS.eaten; ctx.lineWidth = 3;
      ctx.strokeRect(me[2] * CELL - 1.5, me[3] * CELL - 1.5, CELL + 3, CELL + 3);
    }
    this.drawBubble(me);
    this.counter.replaceChildren(String(f.step), h('small', {}, ` / ${this.total}`));
    this.tl.replaceChildren(timeline(this.series, {width: 760, height: 60, step: this.at, total: this.total, onPick: (s) => this.show(s)}));
  }

  drawBubble(me) {
    const d = me && this.decision(me[0]);
    if (!d) { this.bubble.hidden = true; return; }
    const top = d.options[0];
    const scale = this.canvas.getBoundingClientRect().width / this.canvas.width;
    this.bubble.textContent = `${top.label.replace(/ 1 cells?$/, '').replace('move ', '')} ${fmt.pct(top.p)}`;
    this.bubble.style.left = `${(me[2] + 1.2) * CELL * scale}px`;
    this.bubble.style.top = `${(me[3] - 1.1) * CELL * scale}px`;
    this.bubble.hidden = false;
  }

  side() {
    const f = this.frame();
    const n = (sp) => f.animals.filter((a) => a[1] === sp).length;
    this.tiles.replaceChildren(...[0, 1].map((sp) => h('div', {class: 'tile row', style: {gap: '14px'}},
      spriteEl(NAMES[sp], 42), h('div', {}, h('b', {}, n(sp)), h('span', {}, sp ? 'wolves' : 'sheep')))));
    this.chart.replaceChildren(
      h('div', {class: 'legend'}, h('span', {}, h('i', {style: {background: COLORS.sheep}}), `sheep ${n(0)}`),
        h('span', {}, h('i', {style: {background: COLORS.wolf}}), `wolves ${n(1)}`),
        h('span', {style: {marginLeft: 'auto'}}, `step ${f.step}`)),
      populationChart(this.series, {width: 520, height: 170, step: this.at, total: this.total, onPick: (s) => this.show(s)}));
    const kills = f.events.filter((e) => e.cause === 'eaten').length;
    const starved = f.events.filter((e) => e.cause === 'starved').length;
    const sick = f.events.filter((e) => e.cause === 'disease').length;
    const births = f.events.filter((e) => e.kind === 'birth' && e.step > 0).length;
    const parts = [kills && `${kills} ${kills === 1 ? 'kill' : 'kills'}`, starved && `${starved} starved`,
      sick && `${sick} disease`, births && `${births} ${births === 1 ? 'birth' : 'births'}`].filter(Boolean);
    const shown = f.step === 0 ? [] : f.events;
    this.events.replaceChildren(h('h2', {class: 'h2', style: {fontSize: '22px'}}, `Step ${f.step}` + (f.step && parts.length ? ` · ${parts.join(', ')}` : f.step ? ' · nothing happened' : ' · the start')),
      h('div', {class: 'events'}, shown.map((e) => h('button', {class: eventClass(e), onclick: () => {
        const alive = (id) => f.animals.some((a) => a[0] === id);
        const id = alive(e.agent_id) ? e.agent_id : alive(e.other_id) ? e.other_id : null;
        if (id !== null) { this.focus = {id, follow: true}; this.render(); this.drawPanel(); }
      }}, eventText(e)))));
    this.drawPanel();
  }

  async drawPanel() {
    const f = this.frame();
    const me = this.focus && f.animals.find((a) => a[0] === this.focus.id);
    if (!me) {
      this.panel.replaceChildren(h('p', {class: 'small muted'}, 'Hover an animal to see the odds its brain gave for its next move; click it to follow it.'));
      return;
    }
    const [id, sp, , , energy] = me;
    const d = this.decision(id);
    const born = this.born[id];
    const brain = this.brains[NAMES[sp]];
    const percBox = h('div', {class: 'perc'});
    this.panel.replaceChildren(
      h('div', {class: 'row small muted', style: {justifyContent: 'space-between'}},
        this.focus.follow ? [h('span', {}, h('b', {}, 'Following'), ` · trail shows its last ${TRAIL} moves · hover others to look`),
          h('button', {class: 'btn', style: {minHeight: '32px', fontSize: '16px'}, onclick: () => { this.focus = null; this.render(); this.drawPanel(); }}, 'Stop')]
          : h('span', {}, 'hovering · click the animal to follow it')),
      h('div', {class: 'row', style: {margin: '8px 0 12px', gap: '14px'}},
        spriteEl(kindOf(sp, born, f.step), 42),
        h('div', {style: {flex: 1}}, h('div', {class: 'px', style: {fontSize: '28px', lineHeight: 1}}, `${NAMES[sp]} ${id}`),
          h('div', {class: 'tiny muted'}, `energy ${energy}` + (born !== undefined ? ` · age ${f.step - born} steps` : ''))),
        brain ? h('div', {class: 'tiny muted', style: {textAlign: 'right'}}, brain) : null),
      d ? [h('div', {class: 'odds'}, d.options.map((o) => [
        h('span', {style: {fontWeight: o === d.options[0] ? 800 : 400}}, o.label),
        h('span', {class: `bar${o.rolled ? ' rolled' : ''}`}, h('i', {style: {width: `${o.p * 100}%`}})),
        h('span', {class: 'p'}, fmt.pct(o.p))])),
      h('p', {class: 'small', style: {margin: '10px 0'}}, h('span', {class: 'chip tag', style: {background: 'var(--accent)'}}, 'rolled'),
        ` ${d.chosen} · the world samples from these odds`)]
        : h('p', {class: 'small muted'}, f.step >= this.total ? 'The run ends here: no next move.' : 'No decision recorded for this animal.'),
      d ? h('details', {open: true}, h('summary', {class: 'px', style: {fontSize: '20px', cursor: 'pointer', margin: '6px 0'}}, 'What it perceived'), percBox) : null);
    if (!d) return;
    const key = `${f.step + 1}/${id}`;
    if (!this.texts.has(key)) this.texts.set(key, get(`${this.perceptionUrl}?step=${f.step + 1}&id=${id}`).then((r) => r.text).catch(() => ''));
    const text = await this.texts.get(key);
    if (this.focus?.id !== id || this.frame() !== f) return;
    const other = sp === 0 ? /wol(f|ves)/ : /sheep/;
    percBox.replaceChildren(...text.split('\n').filter((l) => l && !l.startsWith('species:')).map((l) => h('span', {
      class: 'chip' + (other.test(l) && !/: (0|none)$/.test(l) ? ' hot' : ''),
    }, l)));
    if (!text) percBox.append(h('span', {class: 'small muted'}, 'Not logged for this step.'));
  }

  destroy() { this.stop(); document.removeEventListener('keydown', this.keys); }
}

function seedTags(world, brains, seeds) {
  return [`${world.name} ${world.width}×${world.height}`,
    ...Object.entries(brains).map(([s, b]) => `${s} ${b.brain}/${b.profile}`),
    `world_seed ${seeds.world_seed}`, `seed ${seeds.seed}`];
}

export async function renderReplay(main, {args: [batch, run]}) {
  main.append(h('div', {class: 'loading'}, 'Loading every step of the run…'));
  const [data, detail] = await Promise.all([get(`run/${enc(batch)}/${enc(run)}/replay`), get(`run/${enc(batch)}/${enc(run)}`)]);
  const brains = Object.fromEntries(Object.entries(detail.meta.brains || {}).map(([s, b]) => [s, `${b.model_version} · ${b.profile}`]));
  const p = new Player(main, data, {
    mode: 'replay', title: run, brains,
    batchLink: h('a', {href: `#/batch/${enc(batch)}`, class: 'small'}, `${batch} ›`),
    tags: seedTags(data.world, detail.brains, detail),
    perceptionUrl: `run/${enc(batch)}/${enc(run)}/perception`,
  });
  return () => p.destroy();
}

export async function renderLive(main) {
  const data = await get('live', {fresh: true});
  if (!data) {
    main.replaceChildren(h('div', {class: 'page'}, h('section', {class: 'box', style: {maxWidth: '640px'}},
      h('h2', {}, 'No live run'),
      h('p', {style: {marginBottom: '14px'}}, 'A live run plays a world in memory, step by step, and writes no run folder. Pick a world and its brains first.'),
      h('a', {class: 'btn go', href: '#/worlds'}, 'Open the world builder'))));
    return null;
  }
  const setup = data.setup.setup;
  const brains = Object.fromEntries(Object.entries(setup.brains).map(([s, b]) => [s, `${b.brain} · ${b.profile}`]));
  const name = data.world.name + (data.setup.variant ? `~${data.setup.variant}` : Object.keys(setup.overrides || {}).length ? ' (changed)' : '');
  const p = new Player(main, data, {
    mode: 'live', title: name, brains, batchLink: null,
    tags: seedTags(data.world, setup.brains, setup),
    perceptionUrl: 'live/perception',
  });
  return () => p.destroy();
}
