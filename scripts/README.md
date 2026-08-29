# Scripts

Working tools, not illustrations. Each has been run against a real 187-part board.

`board_facts.py` and `make_stage_guide.py` need KiCad's Python module. On a system
KiCad install that usually means `/usr/bin/python3`, not a virtualenv:

```bash
/usr/bin/python3 board_facts.py board.kicad_pcb overview
```

---

## `board_facts.py` — answer board questions during bring-up

The one you will reach for constantly. Coordinates come out in millimetres **from the
board's own lower-left corner**, so they can be handed to someone with a ruler — which
matters when the silkscreen has no reference designators on it.

```bash
board_facts.py B.kicad_pcb overview            # size, mounting holes, THT list
board_facts.py B.kicad_pcb part R21 U1         # position, pads, nets, part number
board_facts.py B.kicad_pcb net +3V3            # every pad on a net, holes flagged
board_facts.py B.kicad_pcb connectors          # pin-by-pin, which edge it faces
board_facts.py B.kicad_pcb tht                 # what to leave until last
board_facts.py B.kicad_pcb neighbours U2 --radius 12
board_facts.py B.kicad_pcb json > facts.json   # everything, for other scripts
```

`net` marks plated holes explicitly, because those are your free test points before
connectors are fitted.

---

## `make_stage_guide.py` — interactive assembly guide

```bash
make_stage_guide.py stages.json -o assembly.html
```

Reads the board plus a JSON stage definition and writes **one self-contained HTML
file** — no server, no network, no fonts. See the docstring for the config format.

It reports three things you want to know:

- components listed in a stage that are not on the board (typos)
- components listed in more than one stage
- components in no stage at all — usually the real finding

Features that came out of actually using it: click a table row to flash the part on
the board map and vice versa; out-of-stage parts drawn grey rather than hidden, so a
highlighted part has context; solder jumpers shown as "no part" with what to do
instead; progress saved in `localStorage`.

---

## `selftest_template.py` — MCU-side self-test

Copy into the project, fill in the CONFIG block, run with `mpremote`. Adapt freely.

```bash
mpremote connect /dev/ttyACM0 run selftest.py
```

Run it the moment the MCU first enumerates and **keep the output as a baseline**. Rerun
after every soldering session and diff. A check that changes from OK to failing points
straight at what you just touched.

Two details in there that cost real time to learn:

- `Pin(g, Pin.IN)` does not clear a previously set pull on many ports. Pass `None`
  explicitly, or you leave ~30 µA flowing and someone spends an evening wondering why
  an LED glows.
- A pin driving a transistor base through a resistor reads low with an internal
  pull-up and is not a fault. Whitelist it *with the reason written down*.
