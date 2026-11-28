"""Replay a run as one self-contained HTML file, built only from the ledger and events.

The ledger already records the exact board after every step, so a replay needs
no new log: this module only compacts it (grass + animals, no regrow timers)
and embeds it in a page with a play button and a step slider. The file opens
offline in any browser, so it can be attached to a PR or shown in a demo.
"""

from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path

from herdmind.world.ledger import read_ledger
from herdmind.world.log import EventRecord

EVENTS_FILE = "events.jsonl"
REPLAY_FILE = "replay.html"
SPECIES_CODE = {"sheep": 0, "wolf": 1}


def read_events(run_dir: str | Path) -> list[EventRecord]:
    """Every birth and death in a run folder; empty if the run logged none."""
    path = Path(run_dir) / EVENTS_FILE
    if not path.exists():
        return []
    lines = path.read_text(encoding="utf-8").splitlines()
    return [EventRecord(**json.loads(line)) for line in lines if line]


def replay_data(run_dir: str | Path) -> dict:
    """The compact per-step record the page draws: grass rows, animals and events."""
    run_dir = Path(run_dir)
    events: dict[int, list[dict]] = {}
    for e in read_events(run_dir):
        events.setdefault(e.step, []).append(asdict(e))
    steps = [
        {
            "step": b.step,
            "grass": list(b.grass),
            # [id, species code, x, y, energy] keeps a 100-step run well under 1 MB
            "animals": [
                [a.agent_id, SPECIES_CODE[a.species], a.x, a.y, a.energy] for a in b.animals
            ],
            "events": events.get(b.step, []),
        }
        for b in read_ledger(run_dir)
    ]
    return {"run": run_dir.name, "steps": steps}


def write_replay(run_dir: str | Path) -> Path:
    """Write ``replay.html`` into the run folder and return its path."""
    run_dir = Path(run_dir)
    # "</" inside the JSON would close the script tag early
    payload = json.dumps(replay_data(run_dir), separators=(",", ":")).replace("</", "<\\/")
    out = run_dir / REPLAY_FILE
    out.write_text(_PAGE.replace("__DATA__", payload), encoding="utf-8")
    return out


_PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>herdmind replay</title>
<style>
:root{--bg:#fafaf7;--fg:#222;--muted:#777;--grass:#cfe3b4;--bare:#efeadf;
--sheep:#ffffff;--sheep-edge:#555;--wolf:#b23a2e;--line:#ddd}
@media (prefers-color-scheme:dark){:root{--bg:#18181a;--fg:#e8e8e8;--muted:#999;
--grass:#2f4a2a;--bare:#2a2824;--sheep:#f0f0f0;--sheep-edge:#f0f0f0;--wolf:#e0604f;--line:#333}}
*{box-sizing:border-box}
body{margin:0;padding:16px;background:var(--bg);color:var(--fg);
font:14px/1.4 system-ui,sans-serif}
.wrap{display:flex;flex-wrap:wrap;gap:16px;max-width:980px;margin:auto}
#board{width:min(560px,100%);aspect-ratio:1;border:1px solid var(--line)}
.side{flex:1;min-width:240px}
h1{font-size:16px;margin:0 0 8px}.muted{color:var(--muted)}
.controls{display:flex;gap:8px;align-items:center;margin:8px 0}
button{font:inherit;padding:4px 10px;background:var(--bg);color:var(--fg);
border:1px solid var(--line);border-radius:4px;cursor:pointer}
input[type=range]{flex:1}
#spark{width:100%;height:90px;border:1px solid var(--line)}
ul{padding-left:18px;margin:4px 0;max-height:220px;overflow:auto}
.k-wolf{color:var(--wolf)}
#tip{position:fixed;pointer-events:none;background:var(--fg);color:var(--bg);
padding:2px 6px;border-radius:3px;font-size:12px;display:none}
</style></head><body>
<div class="wrap">
<canvas id="board" width="560" height="560"></canvas>
<div class="side">
<h1 id="title"></h1>
<div class="controls">
<button id="play" aria-label="Play or pause">Play</button>
<button id="prev" aria-label="Previous step">&lt;</button>
<button id="next" aria-label="Next step">&gt;</button>
<input id="slider" type="range" min="0" value="0" aria-label="Step">
</div>
<div><b>Step <span id="step"></span></b> &middot; sheep <span id="ns"></span>
&middot; <span class="k-wolf">wolves <span id="nw"></span></span></div>
<canvas id="spark" width="400" height="90" aria-label="Population over time"></canvas>
<div class="muted">white = sheep, red = wolf, green = grass. Hover an animal for its energy.
Keys: space, arrows.</div>
<h1 style="margin-top:12px">Events this step</h1>
<ul id="events"></ul>
</div></div>
<div id="tip"></div>
<script>
const D = __DATA__;
const S = D.steps, H = S[0].grass.length, W = S[0].grass[0].length;
const board = document.getElementById('board'), ctx = board.getContext('2d');
const spark = document.getElementById('spark'), sctx = spark.getContext('2d');
const slider = document.getElementById('slider'), tip = document.getElementById('tip');
const css = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
const NAME = ['sheep', 'wolf'];
let i = 0, timer = null;
document.getElementById('title').textContent = D.run;
slider.max = S.length - 1;
const counts = S.map(s => [0, 1].map(k => s.animals.filter(a => a[1] === k).length));
const peak = Math.max(1, ...counts.flat());

function drawBoard() {
  const c = board.width / W, s = S[i];
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
    ctx.fillStyle = s.grass[y][x] === '#' ? css('--grass') : css('--bare');
    ctx.fillRect(x * c, y * c, c, c);
  }
  for (const [id, k, x, y] of s.animals) {
    ctx.beginPath();
    ctx.arc((x + .5) * c, (y + .5) * c, c * (k ? .4 : .3), 0, 7);
    ctx.fillStyle = k ? css('--wolf') : css('--sheep');
    ctx.fill();
    if (!k) { ctx.strokeStyle = css('--sheep-edge'); ctx.lineWidth = 1; ctx.stroke(); }
  }
}
function drawSpark() {
  const w = spark.width, h = spark.height, n = Math.max(1, S.length - 1);
  sctx.clearRect(0, 0, w, h);
  [['--sheep-edge', 0], ['--wolf', 1]].forEach(([col, k]) => {
    sctx.strokeStyle = css(col); sctx.lineWidth = 1.5; sctx.beginPath();
    counts.forEach((c, t) =>
      sctx[t ? 'lineTo' : 'moveTo'](t / n * w, h - 4 - c[k] / peak * (h - 8)));
    sctx.stroke();
  });
  sctx.strokeStyle = css('--muted'); sctx.beginPath();
  sctx.moveTo(i / n * w, 0); sctx.lineTo(i / n * w, h); sctx.stroke();
}
function show(n) {
  i = Math.max(0, Math.min(S.length - 1, n));
  slider.value = i;
  document.getElementById('step').textContent = S[i].step;
  document.getElementById('ns').textContent = counts[i][0];
  document.getElementById('nw').textContent = counts[i][1];
  const ul = document.getElementById('events'); ul.innerHTML = '';
  for (const e of S[i].events) {
    const li = document.createElement('li');
    li.textContent = e.kind === 'birth'
      ? `${e.species} ${e.agent_id} born` + (e.other_id >= 0 ? ` (parent ${e.other_id})` : '')
      : `${e.species} ${e.agent_id} ${e.cause}`
        + (e.cause === 'eaten' ? ` by wolf ${e.other_id}` : '');
    if (e.species === 'wolf') li.className = 'k-wolf';
    ul.appendChild(li);
  }
  if (!S[i].events.length) ul.innerHTML = '<li class="muted">none</li>';
  drawBoard(); drawSpark();
}
function toggle() {
  if (timer) { clearInterval(timer); timer = null; }
  else timer = setInterval(() => { if (i >= S.length - 1) toggle(); else show(i + 1); }, 200);
  document.getElementById('play').textContent = timer ? 'Pause' : 'Play';
}
document.getElementById('play').onclick = toggle;
document.getElementById('prev').onclick = () => show(i - 1);
document.getElementById('next').onclick = () => show(i + 1);
slider.oninput = () => show(+slider.value);
document.addEventListener('keydown', e => {
  if (e.key === ' ') { e.preventDefault(); toggle(); }
  if (e.key === 'ArrowLeft') show(i - 1);
  if (e.key === 'ArrowRight') show(i + 1);
});
board.addEventListener('mousemove', e => {
  const r = board.getBoundingClientRect();
  const x = Math.floor((e.clientX - r.left) / r.width * W);
  const y = Math.floor((e.clientY - r.top) / r.height * H);
  const a = S[i].animals.find(a => a[2] === x && a[3] === y);
  tip.style.display = a ? 'block' : 'none';
  if (a) { tip.textContent = `${NAME[a[1]]} ${a[0]} · energy ${a[4]}`;
    tip.style.left = e.clientX + 12 + 'px'; tip.style.top = e.clientY + 12 + 'px'; }
});
board.addEventListener('mouseleave', () => tip.style.display = 'none');
matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => show(i));
show(0);
</script></body></html>
"""
