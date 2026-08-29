# Handoff — enclosure, documentation, and the next person

## STEP export that CAD can actually open

The default "export everything" STEP is an assembly of hundreds of separate solids.
It is tens of megabytes and makes Fusion, SolidWorks or FreeCAD crawl. This is the
usual complaint about board models from EDA tools, and it is entirely avoidable.

Export **three** files with different jobs:

```bash
# 1. Board outline and holes only — one fused solid, tiny
kicad-cli pcb export step --board-only --fuse-shapes --force \
  --user-origin=<board_x>x<board_y>mm -o 1-board-only.step board.kicad_pcb

# 2. Board plus only the parts that need cutouts
kicad-cli pcb export step --subst-models --fuse-shapes --force \
  --user-origin=<board_x>x<board_y>mm \
  --component-filter "J*,SW*,BZ*" -o 2-connectors.step board.kicad_pcb

# 3. Everything, for clearance checks
kicad-cli pcb export step --subst-models --fuse-shapes --force \
  --user-origin=<board_x>x<board_y>mm -o 3-full.step board.kicad_pcb
```

Real sizes from a 187-part board:

| File | Size | Points |
|---|---|---|
| board only | **150 kB** | 586 |
| board + connectors | 4.8 MB | 22,882 |
| everything | 20 MB | 103,862 |

The flags that matter:

- `--board-only` — no component models at all
- `--fuse-shapes` — merges overlapping geometry so the result is one solid rather than
  a pile
- `--component-filter` — wildcards on reference designators; this is what makes file 2
  possible
- `--user-origin` — **set this to the board's lower-left corner** or the model lands
  wherever the EDA page origin happened to be. Note that the Y axis comes out negative;
  mention it so nobody thinks the import failed.

Recommended workflow for the CAD user: build against file 1, import file 2 temporarily
to place cutouts, then hide or delete it.

## Dimensions the enclosure designer needs

Pull these from the board file rather than measuring a picture:

- **Outline and thickness**
- **Mounting holes** — position and drill diameter
- **Every edge-facing connector** — bounding box in board coordinates, and which edge
  it faces
- **Tallest component above the board**, and how far pins protrude below

One caveat on heights: 3D models sometimes exaggerate. On the reference board the
"tallest part" from the full model was 34 mm — an antenna keep-out volume drawn as
geometry, not a physical object. The real answer was 12.3 mm. Sanity-check the tallest
few against the datasheet or a caliper before designing to them.

## What to leave behind

A board that only one person can bring up is a liability. Ship:

- **The interactive assembly guide** (`scripts/make_stage_guide.py` output) — one
  self-contained HTML file, no server, no network
- **The self-test script**, so anyone can rerun it and diff against a known-good log
- **A bring-up log** with the actual numbers measured at each stage. "3.34 V at C76,
  19 V input" is worth more than "power OK", because it is the baseline the next
  failure gets compared against
- **The unresolved list.** Things accepted knowingly, things never exercised. On the
  reference board: three groups of protection components that no test energises, and
  thermal behaviour never measured under real load. Writing that down is the
  difference between a known limitation and a surprise.

## Saying what you actually know

Distinguish these three, out loud, every time:

| | Example |
|---|---|
| **Measured** | "5 V rail reads 5.06 V at 19 V input" |
| **Inferred** | "the catch diode must be connected, because the rail regulates" |
| **Untested** | "the ESD diodes have never conducted; nothing in the test exercises them" |

The temptation at the end of a long bring-up is to summarise everything as working.
Resist it. A board with nine passing stages and three named untested items is a far
more useful artefact than a board someone believes is fully verified.
