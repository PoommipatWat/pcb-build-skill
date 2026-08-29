# Reading a meter on a populated board

More bring-up time is lost to misreading a meter than to actual faults. A populated
board is not a bag of resistors: it is full of capacitors that store charge and
semiconductors that conduct one way and not the other. Both break the intuition that
a resistance reading is a single number.

## Use diode mode for short checks, not ohms

On a rail with hundreds of microfarads across it, the ohms range shows the capacitor
charging: the number drifts for tens of seconds and may never settle. People give up
and guess.

Diode mode sources a larger, better-defined current. The capacitor charges quickly,
then the reading rises to `OL`. A real short stays pinned near `0.00x` and does not
move.

| Diode-mode reading across a rail and ground | Meaning |
|---|---|
| climbs, ends at `OL` | normal |
| settles at 0.3–2 V | normal — there is a diode or an IC bias path (see below) |
| **`0.00x`, rock steady** | **short — stop, do not power up** |

The decision you actually need is "short or not short," and diode mode answers it in
two seconds instead of two minutes.

## Expect asymmetry, and read information from it

Almost every supply rail on a real board has semiconductors across it. So **the two
probe directions give different numbers, and that is diagnostic, not a fault.**

Worked examples from a real 4-layer board:

| Measured across | One direction | Other direction | What it proves |
|---|---|---|---|
| Battery input rail ↔ GND | 1.70 V | 0.525 V | 0.525 V is the TVS clamp conducting forward → **TVS present and correctly oriented** |
| 12 V rail ↔ GND | 1.638 V | **0.33 V** | 0.33 V is the buck's catch diode plus inductor → **diode and inductor both connected** |
| 5 V rail ↔ GND | 1.072 V | **0.324 V** | same structure on the second converter |

The ~1.6–1.7 V readings appeared on **both** buck converters, from their input pins to
ground. That consistency is itself evidence: it is the internal bias network of the
regulator, which means each regulator's input pin is actually connected.

A Schottky reading 0.3–0.35 V and a silicon diode reading 0.5–0.7 V are the two
numbers you will see most. Learn them.

**Corollary:** if you tell someone "expect OL both ways" on a rail that has a catch
diode across it, you have just taught them to report a healthy board as broken. Work
out what is actually across the rail before you state a criterion.

## A reading that drifts is telling you about capacitance, not resistance

Symptoms and causes:

- **Starts low, climbs toward a stable value** — a capacitor charging through the
  resistance you are trying to measure. Wait, or use diode mode.
- **Starts high, falls steadily** — a capacitor that was already charged, discharging
  through your meter. Short the two points together briefly first.
- **Never settles at all** — two capacitors in series through your probes, or a
  reverse-biased junction with leakage. Change technique rather than staring at it.

Rough settling time is `τ = R × C`. A 10 kΩ path with 500 µF across it needs about
5 seconds per time constant, so ~25 s to look settled. Tell the person that number
instead of letting them wonder.

## Isolation barriers

If the board has isolated ground domains, this is the measurement that matters most,
and it is invisible to every automated check.

**Measure every pair, not just each domain against the main ground.** Three domains
means three measurements:

```
GND      ↔ ISO_A     must be open
GND      ↔ ISO_B     must be open
ISO_A    ↔ ISO_B     must be open      ← the one people forget
```

Do this before power, after each stage that adds parts crossing the barrier, and
**again after removing any temporary jumper you added for testing**. Isolated output
stages often have no on-board supply — powering them for a bench test means
temporarily bridging the barrier, and that bridge must come off.

Clean flux around the barrier before measuring, so a leakage reading cannot be blamed
on residue.

## When resistance readings are the right tool

Resistance mode is ideal for anything without a semiconductor in the path:

- **A resistor between two accessible points.** Two 499 Ω parts in parallel reading
  249.5 Ω confirms both are soldered *and* that the copper jumper feeding them is
  intact — three facts from one number.
- **Pull-up and pull-down networks**, measured at a connector hole rather than at the
  resistor. If a 1 kΩ pull-up sits between a supply pin and a signal pin of the same
  connector, both ends are large plated holes and the measurement is trivial.
- **Continuity to identify a hole.** When a connector is not populated and the
  silkscreen has no designators, find ground by beeping each hole against a known
  ground, then count from there.

## Plated holes are free test points

Every through-hole footprint gives you probe access **before** the connector is
soldered — 1–2 mm plated holes are far easier to hit than a 0603 pad. Use them:

- Inject power at a connector's pads by clipping onto them, no soldering, nothing
  protruding through the back, hot plate still usable afterwards.
- Read an isolated output by probing its connector holes.
- Simulate an input by touching a grounded wire to a single signal hole.

Prefer **one** probe point plus a clipped ground lead over bridging two adjacent
holes. On a connector where a supply pin sits next to ground, a slipped probe is a
direct short.

## Voltage checks, with load in mind

A regulator with nothing connected behaves differently from one under load:

- **Diode drops nearly vanish at microamp currents.** A Schottky OR-ing diode that
  drops 0.3 V at 100 mA drops around 0.01 V with only capacitors on the output. Do not
  read that as "the diode is shorted" — note that you cannot tell yet, and check again
  when there is real load.
- **Light load can raise the output.** Switching regulators in pulse-skipping mode
  regulate to the top of their window; a rail measuring 3.44 V unloaded and 3.34 V
  loaded is normal behaviour, not drift.
- **Line regulation is a free test.** Change the input voltage substantially and
  re-measure the outputs. On the reference board, more than doubling the input
  (8.88 V → 19 V) moved a 5 V rail by 0.02 V. That single comparison proves the
  feedback network far better than any absolute reading.

## Sanity-check every number against the design

Before accepting a measurement, compute what it should be:

- A feedback divider sets the output: `Vout = Vref × (1 + Rtop / Rbot)`. If the design
  says 3.331 V and the meter says 3.34 V, that is agreement. If it says 3.44 V, work
  out whether load explains it before hunting for a fault.
- A measured rail-to-rail resistance that matches a divider you can find in the
  schematic — say 168 kΩ from a 68 k + 100 k sense divider — tells you both resistors
  are present. A reading of 140 kΩ instead is the divider in parallel with an IC's
  input leakage, which is still fine.

**Write the expected value down before measuring.** It is the difference between
"5.06 V, good" and twenty minutes of wondering whether 5.06 is close enough to 5.
