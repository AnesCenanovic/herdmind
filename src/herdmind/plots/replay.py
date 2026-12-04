"""Replay a run as one self-contained HTML file, built from its ledger, events and decisions.

The ledger already records the exact board after every step, so a replay needs
no new log: this module only compacts it (grass + animals, no regrow timers),
adds each animal's next decision, and embeds it in a page with a play button and
a step slider. The file opens offline in any browser, so it can be attached to a
PR or shown in a demo. The same page, fed frame by frame, is the live view
(``demo/live.py``).

Frame ``s`` pairs board ``s`` with the decisions of step ``s + 1``: those were made
from exactly that board, so hovering an animal shows what it is about to do, and
the next frame shows what it did. The last frame of a run has no decisions.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from dataclasses import asdict
from pathlib import Path

from herdmind.world.ledger import BoardState, read_ledger
from herdmind.world.log import DECISIONS_FILE, read_decisions, read_events

REPLAY_FILE = "replay.html"
SPECIES_CODE = {"sheep": 0, "wolf": 1}
PROB_DIGITS = 3  # shown as percentages; full precision stays in decisions.jsonl


class Labels:
    """Option labels as small integers, so a frame does not repeat "move north 1 cell"."""

    def __init__(self, labels: Iterable[str] = ()) -> None:
        self.names: list[str] = []
        self._ids: dict[str, int] = {}
        for label in labels:
            self.id(label)

    def id(self, label: str) -> int:
        if label not in self._ids:
            self._ids[label] = len(self.names)
            self.names.append(label)
        return self._ids[label]


def frame(
    board: BoardState,
    events: Iterable[Mapping],
    decisions: Iterable[Mapping],
    labels: Labels,
) -> dict:
    """One step as the page draws it.

    Args:
        board: The board after step ``board.step``.
        events: Births and deaths of that step, as event records.
        decisions: Decision records of step ``board.step + 1`` (made from this board);
            empty for the last step of a run.
        labels: Shared label table; new option labels are added to it.

    Returns:
        ``{"step", "grass", "animals", "events", "decisions"}``. An animal is
        ``[id, species code, x, y, energy]``; a decision is
        ``[id, option label ids, probs, chosen label id]`` with probs aligned to the
        options as the brain saw them (shuffled), and ``chosen`` the sampled option.
    """
    return {
        "step": board.step,
        "grass": list(board.grass),
        # Animals and decisions as short lists: a 100-step micro run is about 1 MB
        "animals": [
            [a.agent_id, SPECIES_CODE[a.species], a.x, a.y, a.energy] for a in board.animals
        ],
        "events": [dict(e) for e in events],
        "decisions": [
            [
                d["agent_id"],
                [labels.id(o) for o in d["options"]],
                [round(p, PROB_DIGITS) for p in d["probs"]],
                labels.id(d["chosen"]),
            ]
            for d in decisions
        ],
    }


def replay_data(run_dir: str | Path) -> dict:
    """The compact per-step record the page draws: grass rows, animals, events, decisions."""
    run_dir = Path(run_dir)
    events: dict[int, list[dict]] = {}
    for e in read_events(run_dir):
        events.setdefault(e.step, []).append(asdict(e))
    decisions: dict[int, list[dict]] = {}
    path = run_dir / DECISIONS_FILE
    for d in read_decisions(path) if path.is_file() else ():
        decisions.setdefault(d["step"], []).append(d)
    labels = Labels()
    steps = [
        frame(b, events.get(b.step, []), decisions.get(b.step + 1, []), labels)
        for b in read_ledger(run_dir)
    ]
    return {"run": run_dir.name, "labels": labels.names, "steps": steps, "live": False}


def page(data: Mapping) -> str:
    """The viewer page with ``data`` embedded (``replay_data`` or a live view's first frame)."""
    # "</" inside the JSON would close the script tag early
    payload = json.dumps(data, separators=(",", ":")).replace("</", "<\\/")
    return _PAGE.replace("__DATA__", payload)


def write_replay(run_dir: str | Path) -> Path:
    """Write ``replay.html`` into the run folder and return its path."""
    run_dir = Path(run_dir)
    out = run_dir / REPLAY_FILE
    out.write_text(page(replay_data(run_dir)), encoding="utf-8")
    return out


_PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>herdmind</title>
<style>
:root{--bg:#fafaf7;--fg:#222;--muted:#777;--grass:#cfe3b4;--bare:#efeadf;
--sheep:#ffffff;--sheep-edge:#555;--wolf:#b23a2e;--line:#ddd;--bar:#8a8a80;--pick:#2b6cb0}
@media (prefers-color-scheme:dark){:root{--bg:#18181a;--fg:#e8e8e8;--muted:#999;
--grass:#2f4a2a;--bare:#2a2824;--sheep:#f0f0f0;--sheep-edge:#f0f0f0;--wolf:#e0604f;--line:#333;
--bar:#6d6d66;--pick:#63a4e8}}
*{box-sizing:border-box}
body{margin:0;padding:16px;background:var(--bg);color:var(--fg);
font:14px/1.4 system-ui,sans-serif}
.wrap{display:flex;flex-wrap:wrap;gap:16px;max-width:1000px;margin:auto}
#board{width:min(560px,100%);aspect-ratio:1;border:1px solid var(--line);cursor:crosshair}
.side{flex:1;min-width:260px}
h1{font-size:16px;margin:0 0 8px}h2{font-size:14px;margin:12px 0 4px}.muted{color:var(--muted)}
.controls{display:flex;gap:8px;align-items:center;margin:8px 0}
button{font:inherit;padding:4px 10px;background:var(--bg);color:var(--fg);
border:1px solid var(--line);border-radius:4px;cursor:pointer}
input[type=range]{flex:1}
#spark{width:100%;height:90px;border:1px solid var(--line)}
ul{padding-left:18px;margin:4px 0;max-height:160px;overflow:auto}
.k-wolf{color:var(--wolf)}
#who{min-height:1.4em}
table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}
td{padding:1px 4px;white-space:nowrap}td.bar{width:45%}
.b{height:10px;background:var(--bar);border-radius:2px}.pick .b{background:var(--pick)}
.pick td{font-weight:600}td.p{text-align:right}
</style></head><body>
<div class="wrap">
<canvas id="board" width="560" height="560" aria-label="World"></canvas>
<div class="side">
<h1 id="title"></h1>
<div class="controls">
<button id="play" aria-label="Play or pause">Play</button>
<button id="prev" aria-label="Previous step">&lt;</button>
<button id="next" aria-label="Next step">&gt;</button>
<input id="slider" type="range" min="0" value="0" aria-label="Step">
</div>
<div><b>Step <span id="step"></span></b> &middot; sheep <span id="ns"></span>
&middot; <span class="k-wolf">wolves <span id="nw"></span></span>
<span id="status" class="muted"></span></div>
<canvas id="spark" width="400" height="90" aria-label="Population over time"></canvas>
<div class="muted">white = sheep, red = wolf, green = grass. Hover an animal for its next
decision; click to keep it. Keys: space, arrows.</div>
<h2>Animal</h2>
<div id="who" class="muted">none</div>
<table id="probs"></table>
<div id="probnote" class="muted"></div>
<h2>Events this step</h2>
<ul id="events"></ul>
</div></div>
<script>
const D = __DATA__;
const S = D.steps, L = D.labels, H = S[0].grass.length, W = S[0].grass[0].length;
const board = document.getElementById('board'), ctx = board.getContext('2d');
const spark = document.getElementById('spark'), sctx = spark.getContext('2d');
const slider = document.getElementById('slider');
const css = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
const $ = id => document.getElementById(id);
const NAME = ['sheep', 'wolf'];
let i = 0, timer = null, hover = null, pinned = null, busy = false, done = !D.live;
const counts = [];
const tally = s => [0, 1].map(k => s.animals.filter(a => a[1] === k).length);
S.forEach(s => counts.push(tally(s)));
$('title').textContent = (D.live ? 'live: ' : '') + D.run;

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
    if (id === (pinned ?? hover)) {
      ctx.strokeStyle = css('--pick'); ctx.lineWidth = 2;
      ctx.strokeRect(x * c + 1, y * c + 1, c - 2, c - 2);
    }
  }
}
function drawSpark() {
  const w = spark.width, h = spark.height, n = Math.max(1, S.length - 1);
  const peak = Math.max(1, ...counts.flat());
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
function cell(text, cls) {
  const td = document.createElement('td'); td.textContent = text;
  if (cls) td.className = cls; return td;
}
function drawAnimal() {
  const id = pinned ?? hover, s = S[i], table = $('probs');
  table.innerHTML = ''; $('probnote').textContent = '';
  const a = s.animals.find(a => a[0] === id);
  if (!a) { $('who').textContent = id === null ? 'none' : `${id} is gone`; return; }
  $('who').textContent = `${NAME[a[1]]} ${a[0]} at (${a[2]}, ${a[3]}), energy ${a[4]}`
    + (pinned !== null ? ' (pinned)' : '');
  const d = s.decisions.find(d => d[0] === id);
  if (!d) {
    $('probnote').textContent = i === S.length - 1 && done ? 'the run ends here'
      : 'no decision from this board yet';
    return;
  }
  const [, opts, probs, chosen] = d;
  // Shown by probability; the brain saw them in a shuffled order.
  const rows = opts.map((o, j) => [o, probs[j]]).sort((p, q) => q[1] - p[1]);
  for (const [o, p] of rows) {
    const tr = document.createElement('tr');
    if (o === chosen) tr.className = 'pick';
    tr.appendChild(cell(L[o]));
    const bar = cell('', 'bar'), b = document.createElement('div');
    b.className = 'b'; b.style.width = (p * 100).toFixed(1) + '%'; bar.appendChild(b);
    tr.appendChild(bar);
    tr.appendChild(cell((p * 100).toFixed(1) + '%', 'p'));
    table.appendChild(tr);
  }
  $('probnote').textContent = `sampled: ${L[chosen]}`;
}
function show(n) {
  i = Math.max(0, Math.min(S.length - 1, n));
  slider.max = S.length - 1; slider.value = i;
  $('step').textContent = S[i].step;
  $('ns').textContent = counts[i][0];
  $('nw').textContent = counts[i][1];
  const ul = $('events'); ul.innerHTML = '';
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
  drawBoard(); drawSpark(); drawAnimal();
}
async function fetchFrame() {
  // Live view: the server runs the world one step further and sends the next frame.
  if (busy || done) return;
  busy = true;
  try {
    const r = await fetch('step', {method: 'POST'});
    const f = await r.json();
    if (f.done) done = true;
    if (f.frame) { S.push(f.frame); counts.push(tally(f.frame)); }
    $('status').textContent = done ? ' · run finished' : '';
  } catch (err) {
    done = true; $('status').textContent = ' · server gone';
  } finally { busy = false; }
}
async function next() {
  if (i >= S.length - 1 && !done) await fetchFrame();
  if (i < S.length - 1) { show(i + 1); return true; }
  return false;
}
function toggle() {
  if (timer) { clearInterval(timer); timer = null; }
  else timer = setInterval(async () => { if (!busy && !(await next())) stop(); }, 200);
  $('play').textContent = timer ? 'Pause' : 'Play';
}
function stop() { if (timer) toggle(); }
$('play').onclick = toggle;
$('prev').onclick = () => show(i - 1);
$('next').onclick = next;
slider.oninput = () => show(+slider.value);
document.addEventListener('keydown', e => {
  if (e.key === ' ') { e.preventDefault(); toggle(); }
  if (e.key === 'ArrowLeft') show(i - 1);
  if (e.key === 'ArrowRight') next();
});
function animalAt(e) {
  const r = board.getBoundingClientRect();
  const x = Math.floor((e.clientX - r.left) / r.width * W);
  const y = Math.floor((e.clientY - r.top) / r.height * H);
  // A wolf on a sheep's cell is the one you see on top, so prefer it.
  const here = S[i].animals.filter(a => a[2] === x && a[3] === y);
  return here.length ? here.sort((p, q) => q[1] - p[1])[0][0] : null;
}
board.addEventListener('mousemove', e => {
  const id = animalAt(e);
  if (id !== hover) { hover = id; drawBoard(); drawAnimal(); }
});
board.addEventListener('mouseleave', () => { hover = null; drawBoard(); drawAnimal(); });
board.addEventListener('click', e => {
  const id = animalAt(e); pinned = id === pinned ? null : id; drawBoard(); drawAnimal();
});
matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => show(i));
show(0);
</script></body></html>
"""
