// The map, drawn on canvas: ground colours blended softly under crisp grass blades, rock
// as a grey tile with a mountain, animals as 12x10 side-view sprites with a 1px outline.
// Pixel art and colours are the design's WorldMap component (docs/ui-design.md).

export const CELL = 24;
const GROUND = {g3: '#4f8f2f', g2: '#6aa63a', g1: '#93b45a', g0: '#a39a52', bare: '#b48c5c', rk: '#8e8e8e'};
const BLADE = ['#2f6b1c', '#24561a'];
const SPECK = '#9a744a';
const BACK = '#7f9443';
// Blades per grass level: [x, y, w, h], light and dark in turn. They shorten with each bite.
const BLADES = {
  g3: [[3,3,2,8],[5,5,2,6],[7,4,2,7],[14,13,2,9],[16,15,2,7],[18,14,2,8],[17,5,2,6],[19,3,2,8],[5,16,2,6],[7,17,2,5]],
  g2: [[3,6,2,5],[5,7,2,4],[7,7,2,4],[14,17,2,5],[16,18,2,4],[18,17,2,5],[17,7,2,4],[19,6,2,5],[5,18,2,4],[7,19,2,3]],
  g1: [[3,9,2,2],[5,9,2,2],[7,9,2,2],[14,19,2,3],[16,20,2,2],[18,20,2,2],[17,9,2,2],[19,9,2,2],[5,20,2,2],[7,20,2,2]],
};
const SPECKS = [[4,6,3,2],[15,15,2,2],[8,19,4,1]];

const SPRITES = {
  sheep: ['............','..wwwwww....','.wwwwwwwwff.','wwwwwwwwwfef','wwwwwwwwwfff','.wwwwwwwww..','..ssssssss..','..f.f..f.f..','..f.f..f.f..'],
  wolf: ['.........g.g','........gggg','g.......gegg','.ggggggggggn','.gglllllgg..','..gggggggg..','..g.g..g.g..','..g.g..g.g..'],
  lamb: ['............','............','............','......wwww..','..wwwwwpppp.','.wwwwwwpkpk.','.wwwwwwpppp.','..ssssss....','..f.f.f.f...'],
  pup: ['............','............','............','.......g.g..','.......gggg.','......ggkgg.','g.ggggggggln','..gllllgg...','..g.g..g.g..'],
};
const OUTLINE = '#2e2740';
const COLORS = {w: '#fffaf0', s: '#e3d8c6', f: '#6b5a6e', e: '#fffaf0', p: '#f2c9c0', k: '#2e2740',
  g: '#8e8aa6', l: '#d6d2e6', n: '#2e2740'};
const WOLF_EYE = '#ffd36e';
export const YOUNG_STEPS = 10;  // lamb and pup for this long after birth: a viewer rule, the world has no age

// A sprite as a 14x12 canvas (the 12x10 art plus a 1px outline on every side).
const spriteCache = new Map();
export function spriteCanvas(kind) {
  if (spriteCache.has(kind)) return spriteCache.get(kind);
  const rows = SPRITES[kind];
  const colors = {...COLORS, ...(kind === 'wolf' || kind === 'pup' ? {e: WOLF_EYE} : {})};
  const c = document.createElement('canvas');
  c.width = 14; c.height = 12;
  const ctx = c.getContext('2d');
  const at = (x, y) => (rows[y] || '')[x] || '.';
  for (let y = -1; y <= rows.length; y++) {
    for (let x = -1; x <= 12; x++) {
      const ch = at(x, y);
      let fill = null;
      if (ch !== '.') fill = colors[ch];
      else if ([[1,0],[-1,0],[0,1],[0,-1],[1,1],[1,-1],[-1,1],[-1,-1]].some(([dx, dy]) => at(x + dx, y + dy) !== '.')) fill = OUTLINE;
      if (fill) { ctx.fillStyle = fill; ctx.fillRect(x + 1, y + 1, 1, 1); }
    }
  }
  spriteCache.set(kind, c);
  return c;
}

// A sprite as an <canvas> element at a given width, for headers and tiles.
export function spriteEl(kind, width = 48) {
  const src = spriteCanvas(kind);
  const c = document.createElement('canvas');
  const scale = Math.max(1, Math.round(width / 14));
  c.width = 14 * scale; c.height = 12 * scale;
  c.className = 'sprite';
  c.setAttribute('aria-hidden', 'true');
  const ctx = c.getContext('2d');
  ctx.imageSmoothingEnabled = false;
  ctx.drawImage(src, 0, 0, c.width, c.height);
  return c;
}

let mountainCanvas = null;
function mountain() {
  if (mountainCanvas) return mountainCanvas;
  const c = document.createElement('canvas');
  c.width = 12; c.height = 12;
  const ctx = c.getContext('2d');
  for (let y = 1; y < 12; y++) {
    for (let x = 0; x < 12; x++) {
      const half = (y - 1) * 0.62, dx = x - 5.5;
      if (Math.abs(dx) > half + 0.5) continue;
      ctx.fillStyle = y <= 3 ? '#f7f7f4' : dx < 0 ? '#c4c4c0' : '#5c5c5c';
      ctx.fillRect(x, y, 1, 1);
    }
  }
  return (mountainCanvas = c);
}

// Each cell's ground kind: rock, grass level 1-3, eaten, or barren (eaten with no grass
// beside it, which regrows slower in worlds with bare_slowdown).
export function groundKinds(grass, rock, maxBites, barren) {
  const H = grass.length, W = grass[0].length;
  const bites = (x, y) => +grass[(y + H) % H][(x + W) % W];
  const kinds = [];
  for (let y = 0; y < H; y++) {
    const row = [];
    for (let x = 0; x < W; x++) {
      if (rock && rock[y] && rock[y][x] === '^') { row.push('rk'); continue; }
      const b = bites(x, y);
      if (b > 0) { row.push('g' + Math.min(3, Math.max(1, Math.ceil(b * 3 / maxBites)))); continue; }
      const near = barren && [[1,0],[-1,0],[0,1],[0,-1]].some(([dx, dy]) => bites(x + dx, y + dy) > 0);
      row.push(!barren || near ? 'g0' : 'bare');
    }
    kinds.push(row);
  }
  return kinds;
}

// The ground of a board at CELL px per cell: blurred colours, then crisp detail on top.
export function drawGround(ctx, kinds) {
  const H = kinds.length, W = kinds[0].length;
  const base = document.createElement('canvas');
  base.width = W * CELL; base.height = H * CELL;
  const b = base.getContext('2d');
  kinds.forEach((row, y) => row.forEach((k, x) => {
    b.fillStyle = GROUND[k === 'rk' ? 'bare' : k];
    b.fillRect(x * CELL, y * CELL, CELL, CELL);
  }));
  ctx.fillStyle = BACK;
  ctx.fillRect(0, 0, W * CELL, H * CELL);
  ctx.save();
  ctx.filter = 'blur(4px)';
  ctx.drawImage(base, 0, 0);
  ctx.restore();
  ctx.imageSmoothingEnabled = false;
  kinds.forEach((row, y) => row.forEach((k, x) => {
    const ox = x * CELL, oy = y * CELL;
    if (k === 'rk') {
      ctx.fillStyle = GROUND.rk;
      ctx.fillRect(ox, oy, CELL, CELL);
      ctx.drawImage(mountain(), ox, oy, CELL, CELL);
    } else if (BLADES[k]) {
      BLADES[k].forEach(([bx, by, bw, bh], i) => { ctx.fillStyle = BLADE[i % 2]; ctx.fillRect(ox + bx, oy + by, bw, bh); });
    } else if (k === 'bare') {
      ctx.fillStyle = SPECK;
      SPECKS.forEach(([bx, by, bw, bh]) => ctx.fillRect(ox + bx, oy + by, bw, bh));
    }
  }));
}

// Which sprite an animal gets: a newborn is a lamb or pup for its first YOUNG_STEPS steps.
export function kindOf(species, born, step) {
  const young = born !== undefined && born > 0 && step - born < YOUNG_STEPS;
  return species === 0 ? (young ? 'lamb' : 'sheep') : (young ? 'pup' : 'wolf');
}

export function drawAnimal(ctx, kind, x, y) {
  ctx.imageSmoothingEnabled = false;
  ctx.drawImage(spriteCanvas(kind), x * CELL, y * CELL + 2, CELL, 21);
}

// A small map for cards: ground colours only, sheep as light and wolves as dark squares.
export function drawThumb(canvas, data, px = 4) {
  const {rock, frame, max_bites: maxBites, barren} = data;
  const kinds = groundKinds(frame.grass, rock, maxBites, barren);
  const H = kinds.length, W = kinds[0].length;
  canvas.width = W * px; canvas.height = H * px;
  const ctx = canvas.getContext('2d');
  kinds.forEach((row, y) => row.forEach((k, x) => { ctx.fillStyle = GROUND[k]; ctx.fillRect(x * px, y * px, px, px); }));
  for (const [, sp, x, y] of frame.animals) {
    ctx.fillStyle = OUTLINE;
    ctx.fillRect(x * px - 1, y * px - 1, px + 2, px + 2);
    ctx.fillStyle = sp === 0 ? '#fffaf0' : '#8e8aa6';
    ctx.fillRect(x * px, y * px, px, px);
  }
  return canvas;
}

// Cells within Manhattan distance r of (cx, cy) on a torus.
export function diamond(cx, cy, r, W, H) {
  const out = [];
  for (let dy = -r; dy <= r; dy++) {
    const span = r - Math.abs(dy);
    for (let dx = -span; dx <= span; dx++) out.push([(cx + dx + W) % W, (cy + dy + H) % H]);
  }
  return out;
}

// A whole board (ground and animals) at full size, for the title screen and the builder.
export function drawBoard(board, W, H) {
  const c = document.createElement('canvas');
  c.width = W * CELL; c.height = H * CELL;
  c.setAttribute('role', 'img');
  c.setAttribute('aria-label', `Starting map, ${W} by ${H}`);
  const ctx = c.getContext('2d');
  drawGround(ctx, groundKinds(board.frame.grass, board.rock, board.max_bites, board.barren));
  for (const [, sp, x, y] of board.frame.animals) drawAnimal(ctx, kindOf(sp, 0, 0), x, y);
  return c;
}
