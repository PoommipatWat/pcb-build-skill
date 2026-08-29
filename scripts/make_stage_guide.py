#!/usr/bin/env python3
"""make_stage_guide.py — build a self-contained interactive assembly guide from a
KiCad board plus a stage definition file.

Why staged: on a dense board, soldering everything and then powering up gives you no
way to localise a fault. Soldering in stages that each end in a measurement tells you
immediately which handful of parts caused a problem.

    make_stage_guide.py stages.json -o assembly.html

The output is one HTML file with no external dependencies — no server, no network,
no fonts to download. Open it with a browser and it works offline.

Stage file format (JSON):

{
  "board":   "hardware/board.kicad_pcb",
  "title":   "Controller rev B",
  "lang":    "en",
  "purchased": { "C25803": "C2989131" },
  "jumpers": { "JP1": ["120R CAN terminator", "leave open unless last node"] },
  "stages": [
    { "id": 1,
      "name": "USB input to 5 V rail",
      "color": "#4ade80",
      "why":  "everything downstream depends on it",
      "refs": ["J9", "U51", "R56"],
      "tests": [
        ["before power", "resistance +5V to GND", "above 1k", "under 50R = short"],
        ["USB plugged", "voltage across C47", "4.9-5.1 V", "0 V = check D44"]
      ] }
  ]
}

`purchased` maps the part number in the board file to the one actually ordered, for
the common case where stock forced a substitution. Both are shown.
"""
import argparse
import html
import json
import sys
from pathlib import Path

try:
    import pcbnew
except ImportError:
    sys.exit("pcbnew module not found — run with the Python that ships with KiCad")

MM = 1e6
LCSC_FIELDS = ('LCSC Part #', 'LCSC Part', 'LCSC', 'MPN', 'Part Number')


def collect(board_path, purchased):
    board = pcbnew.LoadBoard(str(board_path))
    box = board.GetBoardEdgesBoundingBox()
    ox, oy = box.GetLeft() / MM, box.GetTop() / MM
    comps = {}
    for f in board.GetFootprints():
        ref = f.GetReference()
        if ref.upper().startswith('H'):
            continue
        orig = ''
        for name in LCSC_FIELDS:
            try:
                v = f.GetFieldText(name).strip()
            except Exception:
                v = ''
            if v:
                orig = v
                break
        bb = f.GetBoundingBox()
        comps[ref] = dict(
            ref=ref, val=f.GetValue(),
            pkg=f.GetFPIDAsString().split(':')[-1],
            pn=purchased.get(orig, orig),
            orig=orig,
            x=round(bb.GetLeft() / MM - ox, 2), y=round(bb.GetTop() / MM - oy, 2),
            w=round((bb.GetRight() - bb.GetLeft()) / MM, 2),
            h=round((bb.GetBottom() - bb.GetTop()) / MM, 2),
            tht=any(p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH for p in f.Pads()),
        )
    return comps, round(box.GetWidth() / MM, 2), round(box.GetHeight() / MM, 2)


TEMPLATE = r"""<!DOCTYPE html><html lang="__LANG__"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>__TITLE__</title><style>
*{box-sizing:border-box}
body{margin:0;background:#0b1120;color:#e2e8f0;font-family:system-ui,sans-serif;
  display:flex;flex-direction:column;height:100vh}
header{padding:10px 16px;background:#111c33;border-bottom:1px solid #1e293b}
h1{margin:0;font-size:16px;color:#7dd3fc}
#tabs{display:flex;gap:5px;flex-wrap:wrap;margin-top:8px}
#tabs button{background:#1e293b;color:#94a3b8;border:1px solid #334155;border-radius:6px;
  padding:5px 10px;cursor:pointer;font-family:inherit;font-size:12px}
#tabs button.on{color:#0f172a;font-weight:700}
#tabs button.done::after{content:" ✓";color:#4ade80}
main{flex:1;display:flex;min-height:0}
#map{flex:1;min-width:0;background:#0b1120}
#panel{width:430px;overflow:auto;padding:14px;background:#0f172a;
  border-left:1px solid #1e293b}
.why{font-size:12px;color:#94a3b8;line-height:1.6;background:#111c33;
  border-left:3px solid #334155;padding:8px 10px;border-radius:0 6px 6px 0}
table{width:100%;border-collapse:collapse;font-size:12px;margin-top:10px}
th{text-align:left;color:#64748b;font-weight:600;font-size:10px;
  text-transform:uppercase;padding:5px 4px;border-bottom:1px solid #1e293b}
td{padding:4px;border-bottom:1px solid #1e293b22}
tbody tr{cursor:pointer}
tbody tr:hover{background:#1e293b55}
tr.sel{background:#fbbf2433;outline:2px solid #fbbf24;outline-offset:-2px}
tr.sel b{color:#fbbf24}
tr.jmp{background:#1e293b66}
.tag{background:#fbbf24;color:#0f172a;font-size:10px;font-weight:700;
  padding:1px 5px;border-radius:3px;margin-right:5px}
rect.cmp{cursor:pointer}
rect.cmp:hover{stroke:#fbbf24!important}
@keyframes blip{0%,100%{opacity:1}50%{opacity:.15}}
.ring{animation:blip 1s infinite;pointer-events:none}
.test{margin-top:8px;background:#111c33;border:1px solid #1e293b;
  border-radius:6px;padding:8px;font-size:12px;line-height:1.55}
.test .when{color:#7dd3fc;font-weight:700;font-size:10px;text-transform:uppercase}
.test .exp{color:#4ade80}
.test .bad{color:#f87171}
.key{display:inline-block;width:11px;height:11px;border-radius:2px;
  vertical-align:-1px;margin:0 4px 0 10px}
.meta{font-size:11px;color:#64748b;line-height:1.6}
.bar{height:5px;background:#1e293b;border-radius:3px;overflow:hidden;margin:8px 0}
.bar i{display:block;height:100%;background:#4ade80}
code{color:#94a3b8}
</style></head><body>
<header><h1>__TITLE__</h1><div id="tabs"></div></header>
<main>
  <svg id="map" preserveAspectRatio="xMidYMid meet"></svg>
  <div id="panel"></div>
</main>
<script>
const D = __DATA__;
const BW = D.bw, BH = D.bh;
let cur = D.stages[0].id, pick = null;
let prog = {};
try { prog = JSON.parse(localStorage.getItem(D.key) || '{}'); } catch(e) {}
const save = () => localStorage.setItem(D.key, JSON.stringify(prog));

const stage = id => D.stages.find(s => s.id === id);
const ownerOf = r => (D.stages.find(s => s.refs.includes(r)) || {}).id || '-';
const doneCount = s => s.refs.filter(r => prog[r]).length;

function tick(r, v){ if (v) prog[r] = 1; else delete prog[r]; save(); render(); }
function sel(id){ cur = id; pick = null; render(); }

// Clicking a part on the map or a row in the table selects the same part. If it
// belongs to another stage, jump there — people look up the part in their hand.
function choose(r){
  pick = (pick === r) ? null : r;
  if (pick){
    const own = D.stages.find(s => s.refs.includes(pick));
    if (own && own.id !== cur) cur = own.id;
  }
  render();
  if (pick){
    const el = document.getElementById('row-' + pick);
    if (el) el.scrollIntoView({block:'center', behavior:'smooth'});
  }
}

function drawTabs(){
  document.getElementById('tabs').innerHTML = D.stages.map(s => {
    const n = doneCount(s), all = s.refs.length;
    const cls = (s.id === cur ? 'on ' : '') + (all && n === all ? 'done' : '');
    const st = s.id === cur ? `background:${s.color};border-color:${s.color}` : '';
    return `<button class="${cls}" style="${st}" onclick="sel(${s.id})">`
         + `${s.id}. ${s.name} <small>(${n}/${all})</small></button>`;
  }).join('');
}

function drawMap(){
  const s = stage(cur), set = new Set(s.refs);
  const prev = new Set(D.stages.filter(x => x.id < cur).flatMap(x => x.refs));
  const pad = 3, W = BW + pad*2, H = BH + pad*2;
  let back = '', front = '', ring = '';
  let g = `<rect x="${pad}" y="${pad}" width="${BW}" height="${BH}" rx="2"
           fill="#14532d" stroke="#065f46" stroke-width=".4"/>`;

  // Everything is drawn, always. Hiding out-of-stage parts leaves a few coloured
  // dots floating with no way to locate them against the physical board.
  for (const r in D.comps){
    const c = D.comps[r], on = set.has(r), was = prev.has(r), isSel = (r === pick);
    const J = !!c.jmp;
    const fill = isSel ? '#fde047'
               : J ? 'none' : (on ? s.color : (was ? '#64748b' : '#2b3648'));
    const op = isSel ? 1 : (J ? (on?.95:.4) : (on ? (prog[r]?.45:.95) : (was?.5:.65)));
    const stk = isSel ? '#fbbf24'
              : J ? (on ? s.color : '#64748b') : (on ? '#fff' : (was ? 'none' : '#3f4c63'));
    const sw = isSel ? .45 : (J ? .3 : (on ? .18 : (was ? 0 : .12)));
    const dash = (J && !isSel) ? ' stroke-dasharray=".5 .35"' : '';
    const tip = J ? 'solder jumper — nothing to fit · ' + c.jmp[0]
                  : c.val + (c.pn ? ' (' + c.pn + ')' : '');
    const rect = `<rect class="cmp" onclick="choose('${r}')"
      x="${c.x+pad}" y="${c.y+pad}" width="${c.w}" height="${c.h}" rx=".4"
      fill="${fill}" opacity="${op}" stroke="${stk}" stroke-width="${sw}"${dash}>
      <title>${r} — ${tip}${on ? '' : ' · stage ' + ownerOf(r)}</title></rect>`;
    let lbl = '';
    if ((on && c.w > 2.5 && c.h > 1.6) || isSel)
      lbl = `<text x="${c.x+pad+c.w/2}" y="${c.y+pad+c.h/2+0.7}"
        font-size="${isSel?2:1.5}" fill="#0f172a" text-anchor="middle"
        font-weight="700" style="pointer-events:none">${r}</text>`;
    if (on || isSel) front += rect + lbl; else back += rect;
    if (isSel){
      const rr = Math.max(c.w, c.h)/2 + 2.2;
      ring = `<circle class="ring" cx="${c.x+pad+c.w/2}" cy="${c.y+pad+c.h/2}"
              r="${rr}" fill="none" stroke="#fbbf24" stroke-width=".35"/>`;
    }
  }
  const m = document.getElementById('map');
  m.setAttribute('viewBox', `0 0 ${W} ${H}`);
  m.innerHTML = g + back + front + ring;
}

function drawPanel(){
  const s = stage(cur), n = doneCount(s), all = s.refs.length;
  const rows = s.refs.map(r => {
    const c = D.comps[r];
    if (!c) return `<tr><td colspan=5><b>${r}</b> not on this board</td></tr>`;
    if (c.jmp) return `<tr id="row-${r}" class="jmp ${r===pick?'sel':''}"
        onclick="choose('${r}')"><td><input type="checkbox" ${prog[r]?'checked':''}
        onclick="event.stopPropagation()" onchange="tick('${r}',this.checked)"></td>
        <td><b>${r}</b></td><td colspan=3><span class="tag">no part</span>
        ${c.jmp[0]} — <span style="color:#fbbf24">${c.jmp[1]}</span></td></tr>`;
    return `<tr id="row-${r}" class="${r===pick?'sel':''}" onclick="choose('${r}')">
      <td><input type="checkbox" ${prog[r]?'checked':''}
        onclick="event.stopPropagation()" onchange="tick('${r}',this.checked)"></td>
      <td><b>${r}</b></td><td>${c.val}</td>
      <td><code>${c.pn || '-'}</code></td>
      <td style="color:#94a3b8">${c.tht ? 'through-hole' : c.pkg.split('_')[0]}
        <br><span class="meta">${c.x.toFixed(0)}, ${c.y.toFixed(0)} mm</span></td></tr>`;
  }).join('');

  const tests = (s.tests || []).map(t => `<div class="test">
      <div class="when">${t[0]}</div>${t[1]}<br>
      <span class="exp">→ ${t[2]}</span>
      ${t[3] ? `<br><span class="bad">✗ ${t[3]}</span>` : ''}</div>`).join('');

  document.getElementById('panel').innerHTML = `
    <div style="font-size:15px;font-weight:700;color:${s.color}">
      Stage ${s.id} — ${s.name}</div>
    <div class="bar"><i style="width:${all?n/all*100:0}%"></i></div>
    <div class="meta">${n} of ${all} done</div>
    ${s.why ? `<div class="why" style="margin-top:10px">${s.why}</div>` : ''}
    ${tests ? `<div style="margin-top:12px;font-size:12px;color:#7dd3fc;
      font-weight:700">Checks for this stage</div>${tests}` : ''}
    <table><thead><tr><th></th><th>Ref</th><th>Value</th><th>Part no.</th>
      <th>Package / position</th></tr></thead><tbody>${rows}</tbody></table>
    <div class="meta" style="margin-top:10px">
      <b>Click a part on the map</b> or <b>click a row</b> — they select each other.
      Positions are millimetres from the board's lower-left corner.<br>
      <span class="key" style="background:${s.color}"></span>this stage
      <span class="key" style="background:#64748b"></span>already soldered
      <span class="key" style="background:#2b3648;outline:1px solid #3f4c63"></span>later
      <span class="key" style="background:none;outline:1px dashed #94a3b8"></span>jumper
    </div>`;
}

function render(){ drawTabs(); drawMap(); drawPanel(); }
render();
</script></body></html>"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('config')
    ap.add_argument('-o', '--output', default='assembly.html')
    args = ap.parse_args()

    cfg = json.loads(Path(args.config).read_text())
    root = Path(args.config).resolve().parent
    board_path = (root / cfg['board']).resolve()
    comps, bw, bh = collect(board_path, cfg.get('purchased', {}))

    for ref, info in cfg.get('jumpers', {}).items():
        if ref in comps:
            comps[ref]['jmp'] = info

    used, stages, missing = set(), [], []
    for s in cfg['stages']:
        refs = [r for r in s['refs'] if r in comps]
        missing += [r for r in s['refs'] if r not in comps]
        dup = [r for r in refs if r in used]
        if dup:
            print(f"  stage {s['id']}: also listed in an earlier stage: {dup}")
        used.update(refs)
        stages.append(dict(s, refs=refs))

    if missing:
        print(f"  not on the board, dropped: {missing}")
    left = sorted(set(comps) - used)
    if left:
        print(f"  {len(left)} component(s) in no stage: {' '.join(left[:20])}"
              f"{' ...' if len(left) > 20 else ''}")

    data = dict(comps=comps, stages=stages, bw=bw, bh=bh,
                key='asm_' + board_path.stem)
    out = (TEMPLATE
           .replace('__DATA__', json.dumps(data, ensure_ascii=False))
           .replace('__TITLE__', html.escape(cfg.get('title', board_path.stem)))
           .replace('__LANG__', cfg.get('lang', 'en')))
    Path(args.output).write_text(out, encoding='utf-8')
    print(f"{sum(len(s['refs']) for s in stages)} parts in {len(stages)} stages "
          f"-> {args.output}  ({len(out)//1024} kB)")


if __name__ == '__main__':
    main()
