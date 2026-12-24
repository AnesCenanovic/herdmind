// The app shell: a hash router, the header and the title screen. Each page module
// exports render(root, params) and may return a cleanup function (the run screen stops
// its play loop when you leave it).

import {h, get, post, errorBox} from './core.js';
import {drawBoard, spriteEl} from './draw.js';
import * as library from './library.js';
import * as details from './details.js';
import * as player from './player.js';
import * as builder from './builder.js';
import * as guides from './guides.js';

const root = document.getElementById('app');
let cleanup = null;
export let patch = '';

function header(active) {
  const tab = (href, name, label) => h('a', {class: 'tab', href, 'aria-current': active === name ? 'page' : null}, label);
  return h('header', {class: 'hd'},
    h('a', {class: 'mark', href: '#/', 'aria-label': 'herdmind, title screen'}, 'herd', h('span', {class: 'mind'}, 'mind')),
    h('nav', {'aria-label': 'Main'}, tab('#/library', 'library', 'Library'), tab('#/worlds', 'worlds', 'Worlds'), tab('#/live', 'live', 'Live run')),
    h('div', {class: 'boxes'}, h('span', {class: 'patch'}, `patch ${patch}`), h('span', {}, 'local')));
}

function parse() {
  const [path, query = ''] = location.hash.replace(/^#\/?/, '').split('?');
  const parts = path.split('/').filter(Boolean).map(decodeURIComponent);
  return {parts, query: Object.fromEntries(new URLSearchParams(query))};
}

const routes = [
  [[], null, titleScreen],
  [['library'], 'library', library.render],
  [['batch', 1], 'library', details.renderBatch],
  [['run', 2], 'library', details.renderRun],
  [['replay', 2], 'library', player.renderReplay],
  [['live'], 'live', player.renderLive],
  [['worlds'], 'worlds', builder.render],
  [['guide', 1], 'library', guides.render],
];

async function route() {
  if (cleanup) { cleanup(); cleanup = null; }
  const {parts, query} = parse();
  const hit = routes.find(([pat]) => pat[0] === undefined ? !parts.length
    : pat[0] === parts[0] && parts.length === 1 + (pat[1] || 0));
  root.replaceChildren();
  if (!hit) { root.append(header(null), h('div', {class: 'page'}, errorBox(new Error('No such page.')))); return; }
  const [, tab, render] = hit;
  if (tab !== null) root.append(header(tab));
  const main = h('main', {id: 'main'});
  root.append(main);
  window.scrollTo(0, 0);
  try {
    cleanup = (await render(main, {args: parts.slice(1), query})) || null;
  } catch (err) {
    main.replaceChildren(h('div', {class: 'page'}, errorBox(err)));
  }
}

// The title screen: logo, the three ways in, and the starting map of the islands world.
async function titleScreen(main) {
  const live = await get('live', {fresh: true}).catch(() => null);
  const map = h('div', {class: 'title-map'});
  main.append(
    h('div', {class: 'title-main'},
      h('div', {class: 'left'},
        h('div', {class: 'logo'}, spriteEl('sheep', 72), h('h1', {}, 'herd', h('span', {class: 'mind'}, 'mind')), spriteEl('wolf', 72)),
        h('a', {class: 'ts-btn go', href: '#/worlds'}, 'New world'),
        h('a', {class: 'ts-btn', href: '#/live', 'aria-disabled': live ? null : 'true'}, 'Continue live run'),
        h('a', {class: 'ts-btn', href: '#/library'}, 'Library'),
        h('div', {style: {marginTop: '26px', fontSize: '15px', fontWeight: 800}}, `patch ${patch} · local app`)),
      map),
    h('footer', {class: 'about'}, h('div', {class: 'in'},
      h('section', {style: {flex: '2 1 380px'}}, h('h2', {}, 'About'),
        h('p', {}, 'Emergent behaviour in an ecosystem simulation driven by decision models.'),
        h('p', {style: {marginTop: '10px'}}, 'MPVI semester project: "Metode i primjena vještačke inteligencije", zimski semestar 26/27')),
      h('section', {style: {flex: '1 1 220px'}}, h('h2', {}, 'Team'),
        h('ul', {}, ['Anes Ćenanović', 'Faris Crnčalo', 'Zejneb Kost', 'Esma Dizdarević', 'Mentor: Kenan Šehić'].map((n) => h('li', {}, n)))),
      h('section', {style: {flex: '1 1 200px'}}, h('h2', {}, 'License'),
        h('p', {}, 'MIT License · © 2026 Anes Ćenanović'),
        h('p', {style: {marginTop: '6px'}}, h('a', {href: 'https://github.com/AnesCenanovic/herdmind', rel: 'noopener'}, 'github.com/AnesCenanovic/herdmind'))),
      h('img', {src: '/static/etf-unsa.png', alt: 'ETF UNSA', width: 100, height: 100, style: {objectFit: 'contain'}}))));
  try {
    const w = (await get('worlds')).worlds.islands;
    const board = await post('preview', {base: 'islands', overrides: {}, seed: 0, world_seed: 0, steps: 1,
      brains: {sheep: {brain: 'random', profile: 'default'}, wolf: {brain: 'random', profile: 'default'}}});
    map.append(drawBoard(board, w.grid.width, w.grid.height));
  } catch (err) { map.append(errorBox(err)); }
}

async function boot() {
  try { patch = (await get('worlds')).patch; } catch { patch = '?'; }
  window.addEventListener('hashchange', route);
  route();
}
boot();
