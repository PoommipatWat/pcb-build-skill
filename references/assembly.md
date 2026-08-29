# Assembly — deciding what to solder, and in what order

## The hard constraint: through-hole last

Any through-hole pin protruding through the back stops the board sitting flat on a hot
plate, and connectors, switches and buzzers will not survive reflow. So:

```
ALL surface-mount parts, in stage order
        ↓
ALL through-hole parts, in one final pass
```

This is not a preference. Plan around it from the start, because it means several
stages **cannot be fully tested when you solder them** — their connectors do not exist
yet. Say that out loud rather than letting someone think a stage passed.

Extract the list rather than eyeballing it:

```python
tht = [f.GetReference() for f in board.GetFootprints()
       if any(p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH for p in f.Pads())]
```

Watch for parts that are through-hole but do not look it — isolated DC-DC bricks,
test points, and SMD connectors with through-hole anchor tabs.

## Grouping into stages

A stage should be **the smallest set of parts that produces a testable result.**

Order by dependency, not by position on the board:

1. **Input power** — everything downstream is untestable without it
2. **First regulator** — the rail the logic runs on
3. **The MCU** — once it enumerates it becomes your test instrument
4. **Trivial I/O** (LEDs, buzzer) — cheap confidence, exercises GPIO
5. **The hardest package** — do it after the rest works, so failure is unambiguous
6. **Secondary power** — the first high-voltage stage
7. **Peripherals** in dependency order

Two judgement calls worth making explicitly:

- **Anything optional gets its own stage and is marked skippable.** Status LEDs and
  buzzers usually are. Being able to say "skip stage 4 entirely, nothing depends on
  it" saves someone an hour.
- **Solder jumpers are not components.** `JP*`/`SJ*` pads are copper, not parts.
  Listing them as things to solder makes people hunt for a part that does not exist.
  List them separately with what to do: leave open, already bridged at the factory, or
  bridge if you want feature X.

### When you cannot test incrementally, change the strategy

If a run of stages cannot be tested until connectors go on — say 60 identical parts
across 8 channels — the argument for stage-by-stage soldering disappears. Then solder
**by component type** instead: all the 1 kΩ, then all the zeners, then all the
optocouplers.

The reason is a specific failure mode. Two different diodes in the same package
(a zener and a switching diode, both SOD-323) are indistinguishable once they are out
of the bag. Working one part number at a time means only one bag is ever open, which
removes the possibility entirely. If the two types also live in different regions of
the board, say so — it is a second independent check.

## Generating an assembly guide

For anything past ~50 parts, a static list is not enough. `scripts/make_stage_guide.py`
builds a single self-contained HTML file from the board itself:

- Per-stage part list with position, value, and the part number actually purchased
- A board map with every part drawn, so a lone highlighted dot has context
- **Click a row → the part flashes on the map. Click the map → the row scrolls into
  view.** This is the feature people ask for the moment they try to use the guide
- Progress checkboxes saved in `localStorage`
- Per-stage test steps: when to measure, what to measure, expected value, and what a
  bad reading means

Design notes learned the hard way:

- **Draw out-of-stage parts in grey, do not hide them.** Hiding everything else leaves
  a few coloured rectangles floating in space with no way to locate them on the real
  board. Three tiers works well: current stage in colour, earlier stages in light
  grey, later stages in dark grey with an outline.
- **Make grey parts clickable too**, jumping to their stage. People look up a part
  they are holding, not a part in the stage they are on.
- **The purchased part number is not the designed part number.** Stock changes between
  design and order; carry both and show what to actually buy.

## Silkscreen that helps during assembly

Reference designators are useless to a human holding a connector. `R1` and `C1` tell
you nothing, and on a dense board they consume the space that useful labels need.

Consider replacing them with **functional labels on the parts a human interacts
with**: connector pinouts (`ENC1` with `5V A B Z` on the pins), button names
(`BOOT`, `RST`), jumper meanings. Hide the rest.

Two traps if you automate this:

- **Connector bodies are often not on the silkscreen layer.** They live on the
  courtyard and fabrication layers. Collision detection that only looks at silkscreen
  will happily place labels underneath connector housings, where they are invisible on
  the assembled board. Collect obstacles from courtyard and fab layers too.
- **Text bounding boxes are padded.** KiCad's reported bounding box for text includes
  roughly 0.27–0.35 mm of margin per side. Using it for edge-clearance calculations
  wastes space and can push labels inboard unnecessarily; compute the real ink extent
  from glyph size plus stroke thickness.

Silkscreen changes touch no copper, so re-run DRC but expect the netlist to be
identical — and diff the fab outputs to confirm nothing else moved.

## Practical soldering notes

**Flux residue.** No-clean rosin residue is non-conductive and designed to be left on.
The white haze that appears after cleaning is the same rosin, redeposited because the
solvent evaporated before it was wiped away. It is cosmetic.

Clean anyway when: you need to inspect a joint, before placing a part with hidden
pins, or around an isolation barrier before measuring it. Otherwise stop cleaning and
move on — and if measurements on the board come out clean *with* the residue present,
that is direct evidence the residue is not interfering.

Technique that actually works: warm the board to 50–60 °C first (off the heat source),
flood with IPA, and **wick the liquid off the edge onto paper while still wet**.
Blowing air is for moving the liquid off the board, not for drying it in place —
drying in place is what creates the haze. Never apply IPA near a live heat source.

**Test points and connector holes are how you inject power without committing.**
Clip onto the top-side pads of a power connector rather than soldering wires through
it. Nothing protrudes, the hot plate still works, and the setup comes off in seconds.
