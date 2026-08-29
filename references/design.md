# Design — requirements to fabrication files

Condensed from a pipeline proven on two 4-layer boards. Techniques for driving KiCad
headlessly live in the `pcbnew` API; this file is about the decisions and the traps.

## Phase 0 — Lock the requirements

Get all of this settled before drawing anything, and write it back as a numbered list
for the user to confirm:

- **Every power source and its true maximum.** A "12 V" battery is `cells × 4.2 V`.
- **Every interface, and what is on the other end** — connector type and the pinout of
  the thing it plugs into, not just "CAN."
- **Parts the user already owns**, which changes the BOM and sometimes the footprint.
- **Assembly method** — by hand or by the fab. This decides package choices, whether
  you can use fine-pitch parts, and what "cheap" means.
- **Board size, layer count, and physical context** — what mounts above and below,
  which way sensors must face relative to the machine.

## Phase 1 — Research parts before drawing

- **Pinouts from the actual datasheet.** Search results and summaries get pin order
  wrong. On the reference board a web search returned a garbled pinout table for a
  power switch; only fetching the manufacturer PDF settled it.
- **Absolute maximums and enable polarity**, not just typical values.
- **Current budget per rail**, with worst-case margin on anything you designed
  yourself. For an optocoupler input, check the LED current at the driving chip's
  *minimum* output high — not its typical.
- **A complete MCU pin map**, including strapping pins and pins you must not use.
  Lock it before layout.

## Phase 2 — Schematic

Generating the schematic from code makes it regenerable, which matters because you
will change it. Whatever the method:

- **Check pin order on every polarised part.** Symbol conventions are not intuitive:
  a KiCad diode has pin 1 = cathode; an NPN in `Q_NPN_BEC` order is 1=B, **2=E, 3=C**.
  A swapped emitter and collector produces a circuit that is silent and looks correct.
- **Carry the distributor part number as a field** on every component, alongside the
  value.
- **Check in three layers, not one:** ERC clean → every net has at least two nodes
  (catches duplicate references) → a geometric check for labels overlapping stubs of a
  different net, which ERC does not see.
- **Have a human review a rendered schematic** before starting layout.

## Phase 3 — Footprint libraries

- Auto-generated footprints from distributor tools often **embed the source part
  number as a property**. Any reference sharing that footprint inherits the wrong
  number on the PCB. Sweep and correct these before generating the BOM.
- Courtyards from third-party libraries are sometimes smaller than the pads. An
  overlap checker must use `courtyard ∪ pads`, not courtyard alone.

## Phase 4 — Placement

- **Every part gets a fixed, deliberate coordinate.** Randomised or auto-legalised
  placement produces boards nobody can assemble. When a checker reports an overlap,
  move the part by the number it printed — do not estimate geometry mentally.
- **Symmetry is visible and worth enforcing.** Identical connectors share an axis;
  mirrored pairs mirror exactly. A human spots a 10 mm misalignment instantly.
- **Confirm connector orientation with a render before routing.** Which way a plug
  faces is a requirements question, not a layout question.
- Fine-pitch connectors may need a local clearance override, and shell slots become
  non-plated holes.

## Phase 5 — Routing

Order matters:

1. **Escape fine-pitch pads by hand first.** Autorouters cannot get into them.
2. **Route with all track widths set to a single narrow value**, and with no copper
   pours present. Wide tracks in the autorouter's input cause endless rip-up cycles;
   pours hide space it needs.
3. **One full autorouter run, not repair runs.** Repair passes tend not to converge.
4. **Bridge whatever is left by hand**, aiming at the coordinates the DRC report gives
   you — except nets that a plane already handles, where extra traces are clutter you
   will have to delete later.
5. **Pour planes last**, then check each layer's image individually for pours that do
   not reach the board edge.

## Phase 6 — Power widening

Autorouters ignore net classes, so every trace comes out at the width you set in
step 2. Afterwards:

- **Widen power nets segment by segment** — each short segment as wide as the local
  geometry allows, so it is wide where there is room and narrow only at the pinch.
  Obstacles must be evaluated **per layer**: a signal on an inner layer must not
  constrain a trace on the top layer. Vias and through-holes block every layer; SMD
  pads block only their own.
- **Use the empty layer.** The bottom layer of a mostly-top-side board is nearly free;
  straight wide runs there for heavy rails can carry most of the current and cut
  resistance several-fold. Keep switching nodes of DC-DC converters off it — that is
  a radiating loop, not a rail.
- **Stitch ground vias** on a grid, and add guard vias where differential pairs change
  layer.
- **Inner-layer copper is often thinner than outer.** A common 4-layer stackup uses
  half the copper weight on inner layers, so an inner trace carries roughly a third of
  what the same width carries outside. Budget accordingly rather than assuming
  symmetry — this error once inflated a sign-off by more than 3×.
- Remaining narrow necks are acceptable **if** you compute the current they carry and
  record why you accepted them.

## Phase 7 — Silkscreen

See `assembly.md` — the choice between reference designators and functional labels
matters more than it looks, and the automation traps are real.

## Phase 8 — Outputs and audit

- Regenerate everything from the source of truth; never hand-patch an intermediate.
- **Run DRC at every severity, not just errors.** Warnings include hole-to-hole
  spacing and dangling tracks, which the fab does care about.
- Confirm the BOM row count and the placement file reference count agree with the
  board.
- **Audit until a pass finds nothing new, and change the angle each time.** Re-reading
  with the same checklist finds the same nothing. Ask different questions: "what did we
  never test?", "what is the most expensive part to get wrong?", "what would a person
  assembling this by hand curse at?"

## Known blind spots

These pass every automated check and must be inspected deliberately:

- **A part number that does not match its value.** Nothing compares them. See
  `sourcing.md`.
- **A via inside an SMD pad.** DRC is silent. During hand soldering the solder wicks
  down the hole and starves the joint. If you cannot move it, use ENIG and know it is
  there.
- **A slot or complex board outline.** Frequently unchecked; confirm against the fab's
  capabilities by hand.
- **Connection width.** Some DRC installations ship with the check disabled, so a
  trace can enter a pad through a hair-thin neck and pass.
- **Silkscreen under a connector body.** Legal in copper terms, invisible in reality.
