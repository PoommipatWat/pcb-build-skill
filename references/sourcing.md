# Sourcing — turning a finished board into an order

## The BOM is not the shopping list

A BOM generated from a PCB contains exactly the parts that solder **to** the board. It
can never contain:

- **Cable-side connector halves** — housings, crimp terminals, mating plugs
- **The crimp tool** for those terminals (generic pliers will not do it)
- Standoffs, screws, enclosure hardware
- Anything the design assumes the user already owns

This is not an oversight you can catch by checking the BOM more carefully — the
information is not in the board file. A board that passed several "is anything
missing?" reviews still shipped with eight male JST headers and no housings, no
terminals, and no crimp tool, which is a board you cannot connect a single wire to.

**Do this instead:** walk every connector footprint on the board and ask, one at a
time, *"what plugs into this, and is it in the order?"* Then decide per connector
whether to buy the parts or buy pre-made cables. If the user does not own a crimp
tool, pre-made cables are almost always the better answer.

## Check stock and MOQ live, per part

Two failure modes, both expensive:

**Stock disappears between design and order.** A part chosen months ago can be at zero
when you order. Verify every line at order time, not at design time. Have a
substitution plan for anything single-sourced: same footprint, same pinout, and
re-derive any values that depend on it.

**Minimum order quantity dominates the price of one board.** Distributors sell in
reels and packs. For a one-off, the bill is set by MOQs, not by what the board uses,
and the second board often costs a fraction of the first because the MOQs are already
covered. Quantify this before advising anyone to "just buy spares" — on the reference
board, deliberately-added spares cost more than the MOQ overshoot they were meant to
absorb.

Produce two artefacts, not one:

1. **An upload file** in the distributor's cart format
2. **A human-readable detail sheet** — per line: quantity actually used, quantity
   ordered, MOQ, unit price, stock on the date checked, and *why* it differs from the
   design part

The second one is what lets someone check the order, substitute a part, or reorder in
six months.

## Never guess a part number

Open the product page for the exact number and read the value off it. Do not infer
from a similar number, do not trust a cached memory, do not assume adjacent numbers
are adjacent values.

This is not hypothetical. On the reference board, three substitutions were made by
picking "something close":

| Wanted | Number used | What that number actually is |
|---|---|---|
| 200 kΩ | C25803 | 100 kΩ |
| 62 kΩ | C23231 | 68 kΩ |
| 6.8 µH | C167963 | 4.7 µH |

All three passed ERC, DRC, netlist audit, BOM parity and a multi-pass review, because
**no automated check compares a part number against the value printed next to it**.
The feedback divider would have produced 1.98 V instead of 3.3 V — a dead board on
arrival, with nothing in any log to explain it.

Two habits that prevent this:

- Record the value **and** the number together in the design, and verify the pair at
  order time by opening the page.
- Before soldering, read the marking on the physical part. A 4-digit code on an 0603
  resistor takes five seconds to check and catches everything upstream.

## Verify the values that can destroy something

Not all wrong values are equal. Before soldering, identify the parts where an error
does damage rather than just failing:

- **Feedback dividers.** `Vout = Vref × (1 + Rtop / Rbot)`. If `Rbot` is missing
  entirely the output runs to the input voltage — 12 V into a 5 V rail, killing
  everything downstream. If the two are swapped you get a low, harmless voltage.
- **Current-limit resistors** on power switches and LED drivers.
- **Anything that sets a reference or a threshold.**

Call these out by name with their expected marking before assembly starts, and check
them physically. Everything else can be caught later by measurement.

## Bare board options

For a hand-assembled prototype:

- **ENIG over HASL** if there is any fine-pitch or hidden-pin package, or any via in a
  pad. Flat gold pads place and reflow far more predictably than uneven HASL.
- **A stencil** pays for itself the moment there is a package you cannot hand-solder.
  Match the stencil to the board outline; check the aperture area ratio
  `AR = (L×W) / (2×(L+W)×t)` is at least 0.66 for the smallest aperture, or paste will
  stay in the stencil instead of on the pad.
- **Order at least two boards.** The marginal cost is small and the first one is where
  you learn. On the reference project the first board was scrapped; without a spare
  the project would have stopped for weeks.

## Before placing the order

- Fab outputs regenerated from the current board file, and diffed against what you
  reviewed — the only differences should be timestamps
- Every line item checked for stock **today**
- Mating connectors and tooling added by hand
- Damage-capable values identified and flagged
- The order placed **by the person paying for it**. Prepare the files, state clearly
  what is ready, and stop.
