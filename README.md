# pcb-build

A [Claude Code](https://claude.com/claude-code) skill for taking a custom PCB from
idea to a board you can prove works.

Most PCB guidance stops at "send the Gerbers." That is the halfway point. The
expensive failures happen after the parts arrive: a bridged pad you cannot see, a chip
rotated one pad position, a rail reading 0 V for a reason nobody wrote down.

This skill covers the whole arc, but its centre of gravity is the second half —
**assembling and bringing up a board so that every claim about it is backed by a
measurement.**

## Install

```bash
git clone https://github.com/PoommipatWat/pcb-build-skill ~/.claude/skills/pcb-build
```

Or drop the folder into `.claude/skills/` inside a project to scope it there. No
configuration, no dependencies to install for the skill itself.

Claude picks it up automatically when you talk about designing a PCB, preparing a
JLCPCB/LCSC order, planning a soldering order, debugging a board that will not power
up, or interpreting a multimeter reading.

## What is in it

| File | |
|---|---|
| `SKILL.md` | Seven non-negotiables, and a map of where to read next |
| `references/bringup.md` | The method: staged assembly, MCU-as-instrument, a catalogue of real failures |
| `references/measurement.md` | Reading a meter on a populated board without fooling yourself |
| `references/design.md` | Requirements through fab files, plus the blind spots DRC cannot see |
| `references/assembly.md` | Soldering order, silkscreen for humans, flux |
| `references/sourcing.md` | MOQ, stock, and the parts a BOM can never contain |
| `references/handoff.md` | Lightweight STEP for CAD, and what to leave behind |
| `scripts/board_facts.py` | Ask a KiCad board where a part is, what is on a net, which holes to probe |
| `scripts/make_stage_guide.py` | Generate a self-contained interactive assembly guide |
| `scripts/selftest_template.py` | MicroPython harness: pin states, bridge scan, I²C |

## The one rule

> Never energise a rail you have not measured first, and never claim a stage works
> until an instrument says so.

Everything else follows from that.

## A sample of what is inside

Reading a meter across a supply rail, from a real board:

| Measured across | One way | Other way | What it proves |
|---|---|---|---|
| Battery input ↔ GND | 1.70 V | 0.525 V | TVS present and correctly oriented |
| 12 V rail ↔ GND | 1.638 V | **0.33 V** | catch diode *and* inductor both connected |

If you tell someone "expect OL both ways" on a rail with a catch diode across it, you
have just taught them to report a healthy board as broken.

## Requirements

- **KiCad 9** for the scripts — `pcbnew` Python module and `kicad-cli`. The STEP
  flags used in `handoff.md` (`--fuse-shapes`, `--component-filter`, `--board-only`)
  are KiCad 9 and later.
- **A multimeter with diode mode.** Not optional — diode mode is what distinguishes
  "not connected" from "connected but unpowered."
- Optional, if the board has a microcontroller: `esptool` and `mpremote`.

## Scope and limits

Honest about what this is:

- **Derived from one project in depth** — a 100×100 mm 4-layer ESP32-S3 controller,
  187 components, three isolated ground domains, hand-assembled, plus one earlier
  board scrapped before this method existed. The numbers quoted are real measurements
  from that work, not illustrations.
- **The scripts are tested against that one board.** They use reasonable heuristics
  that will not fit every project: `board_facts.py` treats references starting with
  `H` as mounting holes and `J`/`P`/`X` as connectors. Read them before trusting them;
  they are short on purpose.
- **The bring-up material is the strongest part.** It comes from finding and fixing
  real faults. The design chapter is more of a condensed checklist — sound, but it
  will not replace a proper hardware-design text.
- **Nothing here substitutes for the datasheet.** The skill says so repeatedly because
  the mistakes that cost the most were all "I was fairly sure about that pinout."

Issues and pull requests welcome, especially from anyone who runs it on a board that
is not an ESP32.

## License

MIT — see [LICENSE](LICENSE).
