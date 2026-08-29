---
name: pcb-build
description: Take a custom PCB from idea to a board that provably works — requirements, KiCad design, fab/assembly files, LCSC sourcing, staged hand-assembly, and instrument-driven bring-up. Use when designing a PCB, preparing JLCPCB/LCSC orders, planning a soldering order, debugging a board that does not power up or enumerate, interpreting multimeter readings on a populated board, or generating an interactive assembly guide. Covers KiCad 9 headless (pcbnew, kicad-cli), MicroPython/mpremote as a test harness, and STEP export for enclosure design.
---

# PCB Build — idea to a board you can prove works

Most PCB guidance stops at "send the Gerbers." **That is the halfway point.** The
expensive failures happen after the parts arrive: a bridged pad you cannot see, a
chip rotated one pad position, a rail that reads 0 V for a reason nobody wrote down.

This skill covers the whole arc, but its centre of gravity is the second half:
**assembling and bringing up a board so that every claim about it is backed by a
measurement.**

Proven on a 100×100 mm 4-layer ESP32-S3 robot controller: 187 components,
3 isolated ground domains, hand-soldered, 9 verification stages, one board scrapped
before the method existed and one board brought up cleanly after.

## The one rule that matters most

> **Never energise a rail you have not measured first, and never claim a stage
> works until an instrument says so.**

Everything else in this skill is a consequence of that rule. The board that got
scrapped was assembled in one sitting and powered up once; a 0.5 Ω short between
3.3 V and ground took hours to chase and was never found. The board that worked was
assembled in nine stages with a resistance check before every power-up.

## Route by what you are doing

| You are… | Read |
|---|---|
| Starting a new board, choosing parts, laying it out | `references/design.md` |
| Turning a finished board into an order | `references/sourcing.md` |
| Deciding what to solder, in what order | `references/assembly.md` |
| Powering a board for the first time, or it does not work | `references/bringup.md` ← **start here when debugging** |
| Reading a meter and unsure what the number means | `references/measurement.md` |
| Handing the board to CAD for an enclosure | `references/handoff.md` |

Scripts in `scripts/` are working tools, not examples. See `scripts/README.md`.

## Non-negotiables

**1. Passing DRC is necessary, never sufficient.**
DRC checks copper geometry. It does not check that a part number matches its value,
that a transistor's pins are in the right order, that a silkscreen label points at the
right component, or that a via sits inside a pad you have to hand-solder. Every one of
those has shipped on a DRC-clean board.

**2. File rules must be at least as strict as the factory's.**
A `.kicad_pro` with `min_text_thickness: 0.08` will pass DRC and come back with
unreadable silkscreen from a fab that prints 0.15 mm minimum. Audit the rules, not
just the violations.

**3. Checkpoint every time DRC passes.**
`cp board.kicad_pcb checkpoints/NN-description.kicad_pcb`. Headless scripts that
mutate a board can destroy a night's work in one bad run.

**4. Through-hole parts go last. Always.**
The moment any THT pin protrudes through the back, the board no longer sits flat on a
hot plate, and connectors and switches will not survive reflow anyway. Finish every
surface-mount part first. This constraint drives the entire assembly order — see
`references/assembly.md`.

**5. Fix upstream, then regenerate.**
If the schematic is generated from code, never hand-edit the intermediate. Change the
generator and rebuild the whole chain, or the next regeneration silently reverts you.

**6. Humans catch what scripts cannot.**
Render the board and have someone look at it. People spot a connector facing the wrong
way, a label attached to the wrong part, and a row that is 10 mm out of line. Scripts
do not, because scripts check what you thought to ask.

**7. Ask the board, do not guess.**
If the board has a microcontroller, flash MicroPython and use it as a test instrument:
scan I²C, probe pin states, drive outputs, hunt solder bridges across every GPIO pair.
This turns "I think it is fine" into a log. See `references/bringup.md`.

## Shape of the work

```
DESIGN ─────────────────────────────────────────────────────
  requirements → part research → schematic → placement
  → routing → power widening → silkscreen → BOM/fab files
  → audit passes until nothing new is found

ORDER ──────────────────────────────────────────────────────
  bare PCB + parts, with live stock and MOQ checked per part
  ⚠ the BOM never contains the cable-side connectors

ASSEMBLE ───────────────────────────────────────────────────
  split into stages that each end in a real measurement
  all SMD first, in stage order · all THT last, in one pass

BRING UP ───────────────────────────────────────────────────
  per stage:  resistance check → power → measure → log
  never advance past a stage that has not passed

HAND OFF ───────────────────────────────────────────────────
  lightweight STEP for the enclosure · assembly guide
  · self-test script the next person can rerun
```

## Tooling assumed

- **KiCad 9** with `kicad-cli` and the `pcbnew` Python module (headless is fine;
  Docker `kicad/kicad:9.0` works)
- **A multimeter with a diode test mode.** Not optional. Diode mode distinguishes
  "not connected" from "connected but unpowered" — plain resistance mode cannot.
- **A microcontroller on the board**, if there is one, plus `esptool` and `mpremote`
  (or the equivalent for your MCU)
- Optional: hot plate or hot air, magnification, flux, IPA

## Scope and limits

Derived in depth from one project: a 100×100 mm 4-layer ESP32-S3 controller with
187 components and three isolated ground domains, hand-assembled — plus an earlier
board that was scrapped before this method existed. Every number quoted is a real
measurement from that work.

The bring-up and measurement material is the strongest part, because it came from
finding real faults. The design chapter is a condensed checklist: sound, but not a
substitute for a hardware-design text. The scripts have been run against that one
board and use heuristics (references starting `H` are mounting holes, `J`/`P`/`X`
are connectors) that will not fit every project — read them before trusting them.

## What this skill will not do for you

- It will not place an order on anyone's behalf. Ordering spends real money and is
  the user's decision; prepare the files and stop.
- It will not tell you a board is fine because it looks fine. If a claim is not
  backed by a measurement, say so in those words.
- It will not guess a part number. Open the distributor page for the exact part and
  read the value off it. Substituting "something close" has produced a 1.98 V rail
  where 3.3 V was designed, on a board that passed every automated check.
