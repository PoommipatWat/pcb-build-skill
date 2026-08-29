#!/usr/bin/env python3
"""board_facts.py — pull the facts you need during assembly and bring-up out of a
KiCad board file.

During bring-up you constantly need answers like "where is R21 physically", "which
hole of J1 is ground", "what else is on this net", "which parts are through-hole".
Reading them off a schematic is slow and error-prone; this reads the board directly.

All coordinates are millimetres measured from the board's own lower-left corner, so
they can be handed straight to a person with a ruler.

Requires the KiCad Python module (`import pcbnew`). Run with the interpreter KiCad
was built against, e.g. /usr/bin/python3 on a system KiCad install.

    board_facts.py BOARD.kicad_pcb overview
    board_facts.py BOARD.kicad_pcb part R21 U1 J5
    board_facts.py BOARD.kicad_pcb net +3V3 GND
    board_facts.py BOARD.kicad_pcb connectors
    board_facts.py BOARD.kicad_pcb tht
    board_facts.py BOARD.kicad_pcb neighbours U2 --radius 12
    board_facts.py BOARD.kicad_pcb json > facts.json
"""
import argparse
import json
import sys

try:
    import pcbnew
except ImportError:
    sys.exit("pcbnew module not found — run with the Python that ships with KiCad")

MM = 1e6


def load(path):
    b = pcbnew.LoadBoard(path)
    box = b.GetBoardEdgesBoundingBox()
    return b, (box.GetLeft() / MM, box.GetTop() / MM), box


def fp_rows(board, ox, oy):
    """One dict per footprint, with everything worth knowing during assembly."""
    out = []
    for f in board.GetFootprints():
        bb = f.GetBoundingBox()
        pos = f.GetPosition()
        pads = []
        for p in f.Pads():
            pp = p.GetPosition()
            pads.append(dict(
                num=p.GetNumber(), net=p.GetNetname(),
                x=round(pp.x / MM - ox, 2), y=round(pp.y / MM - oy, 2),
                drill=round(p.GetDrillSize().x / MM, 2),
                pth=p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH,
            ))
        fields = {}
        for fld in f.GetFields():
            t = fld.GetText().strip()
            if t:
                fields[fld.GetName()] = t
        out.append(dict(
            ref=f.GetReference(), value=f.GetValue(),
            footprint=f.GetFPIDAsString().split(':')[-1],
            x=round(pos.x / MM - ox, 2), y=round(pos.y / MM - oy, 2),
            x0=round(bb.GetLeft() / MM - ox, 2), y0=round(bb.GetTop() / MM - oy, 2),
            x1=round(bb.GetRight() / MM - ox, 2), y1=round(bb.GetBottom() / MM - oy, 2),
            bottom=f.GetLayer() == pcbnew.B_Cu,
            tht=any(p['pth'] for p in pads),
            fields=fields, pads=pads,
        ))
    return sorted(out, key=lambda r: r['ref'])


def edges_of(r, w, h, margin=8.0):
    e = []
    if r['x0'] < margin:
        e.append('left')
    if r['x1'] > w - margin:
        e.append('right')
    if r['y0'] < margin:
        e.append('top')
    if r['y1'] > h - margin:
        e.append('bottom')
    return e


def cmd_overview(rows, w, h, args):
    print(f"Board            {w:.2f} x {h:.2f} mm")
    print(f"Footprints       {len(rows)}")
    print(f"Through-hole     {sum(1 for r in rows if r['tht'])}")
    print(f"On bottom side   {sum(1 for r in rows if r['bottom'])}")
    holes = [r for r in rows if not r['pads'] or all(p['net'] == '' for p in r['pads'])]
    mount = [r for r in rows if r['ref'].upper().startswith('H')]
    if mount:
        print("\nMounting holes (x, y, drill mm)")
        for r in mount:
            d = max((p['drill'] for p in r['pads']), default=0)
            print(f"  {r['ref']:6} {r['x']:6.1f} {r['y']:6.1f}   {d:.1f}")
    tall = [r for r in rows if r['tht'] and not r['ref'].upper().startswith('H')]
    if tall:
        print(f"\nThrough-hole parts — solder these LAST ({len(tall)})")
        print("  " + "  ".join(r['ref'] for r in tall))


def cmd_part(rows, w, h, args):
    want = {p.upper() for p in args.refs}
    for r in rows:
        if r['ref'].upper() not in want:
            continue
        kind = 'THT' if r['tht'] else ('bottom SMD' if r['bottom'] else 'SMD')
        print(f"\n{r['ref']}  {r['value']}   [{kind}]  {r['footprint']}")
        print(f"  centre  x={r['x']:.1f}  y={r['y']:.1f}     "
              f"box {r['x0']:.1f},{r['y0']:.1f} .. {r['x1']:.1f},{r['y1']:.1f}")
        e = edges_of(r, w, h)
        if e:
            print(f"  faces board edge: {', '.join(e)}")
        for k, v in r['fields'].items():
            if k not in ('Reference', 'Value', 'Footprint', 'Datasheet'):
                print(f"  {k}: {v}")
        for p in r['pads']:
            hole = f"  hole {p['drill']:.1f}mm" if p['drill'] else ""
            print(f"    pad {p['num']:>4}  {p['net']:<22} "
                  f"x={p['x']:6.1f} y={p['y']:6.1f}{hole}")


def cmd_net(rows, w, h, args):
    for name in args.nets:
        hits = [(r, p) for r in rows for p in r['pads'] if p['net'] == name]
        print(f"\n{name}  —  {len(hits)} pad(s)")
        if not hits:
            print("  (no such net; names are case-sensitive)")
        for r, p in hits:
            hole = " (plated hole — probe here)" if p['drill'] else ""
            print(f"  {r['ref']:6}.{p['num']:<4} {r['value']:<18} "
                  f"x={p['x']:6.1f} y={p['y']:6.1f}{hole}")


def cmd_connectors(rows, w, h, args):
    for r in rows:
        if not (r['ref'][0] in 'JPX' or r['ref'].upper().startswith('SW')):
            continue
        if not r['tht'] and not args.all:
            continue
        e = edges_of(r, w, h)
        print(f"\n{r['ref']}  {r['value']}    edge: {', '.join(e) or 'interior'}")
        for p in r['pads']:
            if p['net'].startswith('unconnected'):
                continue
            print(f"    hole {p['num']:>3} = {p['net']:<20} "
                  f"x={p['x']:6.1f} y={p['y']:6.1f}")


def cmd_tht(rows, w, h, args):
    print("Through-hole parts — solder after every SMD part is done")
    for r in rows:
        if not r['tht'] or r['ref'].upper().startswith('H'):
            continue
        d = max(p['drill'] for p in r['pads'] if p['drill'])
        print(f"  {r['ref']:6} {r['value']:<22} {len(r['pads']):2} pins  "
              f"largest hole {d:.1f} mm   at {r['x']:.1f}, {r['y']:.1f}")


def cmd_neighbours(rows, w, h, args):
    tgt = next((r for r in rows if r['ref'].upper() == args.ref.upper()), None)
    if not tgt:
        sys.exit(f"no footprint named {args.ref}")
    print(f"Within {args.radius} mm of {tgt['ref']} ({tgt['x']:.1f}, {tgt['y']:.1f}):")
    near = []
    for r in rows:
        if r is tgt:
            continue
        d = ((r['x'] - tgt['x']) ** 2 + (r['y'] - tgt['y']) ** 2) ** 0.5
        if d <= args.radius:
            near.append((d, r))
    for d, r in sorted(near):
        print(f"  {d:5.1f} mm  {r['ref']:6} {r['value']:<20} "
              f"at {r['x']:.1f}, {r['y']:.1f}")


def cmd_json(rows, w, h, args):
    json.dump(dict(width=w, height=h, footprints=rows), sys.stdout, indent=1)


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('board')
    sub = ap.add_subparsers(dest='cmd', required=True)
    sub.add_parser('overview')
    p = sub.add_parser('part'); p.add_argument('refs', nargs='+')
    p = sub.add_parser('net'); p.add_argument('nets', nargs='+')
    p = sub.add_parser('connectors'); p.add_argument('--all', action='store_true')
    sub.add_parser('tht')
    p = sub.add_parser('neighbours')
    p.add_argument('ref'); p.add_argument('--radius', type=float, default=10.0)
    sub.add_parser('json')
    args = ap.parse_args()

    board, (ox, oy), box = load(args.board)
    w, h = box.GetWidth() / MM, box.GetHeight() / MM
    rows = fp_rows(board, ox, oy)
    globals()[f'cmd_{args.cmd}'](rows, w, h, args)


if __name__ == '__main__':
    main()
