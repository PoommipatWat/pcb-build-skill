# Bring-up — proving a board works, one stage at a time

This is the part that saves boards. Read it before the first power-up, and read it
again when something does not work.

## The protocol

For **every** stage, in this order, no exceptions:

```
1. SOLDER      the parts for this stage only
2. INSPECT     resistance / diode checks with NO power applied
3. ENERGISE    only after step 2 passes
4. MEASURE     the specific expected values for this stage
5. LOG         write down what you measured, not "OK"
```

Step 2 is the one people skip and the one that matters. A short between a supply rail
and ground is trivially detectable with an unpowered meter and nearly impossible to
find once you have soldered 180 parts and the board is drawing 2 A into a dead short.

### Choosing stage boundaries

A stage must end in something you can **actually measure right now**. Not "this part
is soldered" — "this rail reads 3.34 V" or "the computer enumerates the device."

Order stages by dependency, cheapest and most fundamental first:

```
input power → first regulator → MCU → simple I/O
→ hard-to-solder parts → secondary power → peripherals
```

Put the hardest package (BGA/LGA/QFN, or anything with hidden pins) **after** the MCU
works, so that when it fails you already know the rest of the board is good. Put
anything you cannot test yet — because it needs a connector or an external supply —
into its own late stage, and say so explicitly rather than pretending it passed.

## Use the microcontroller as your test instrument

This is the single highest-leverage technique in this skill. If the board has an MCU
that enumerates, flash a REPL onto it (MicroPython for ESP32/RP2040/STM32) and drive
the board from the host:

```bash
uv tool install esptool mpremote          # or pip
esptool.py --port /dev/ttyACM0 --chip esp32s3 erase-flash
esptool.py --port /dev/ttyACM0 --chip esp32s3 --baud 460800 write-flash 0x0 firmware.bin
mpremote connect /dev/ttyACM0 run test.py
```

Now an assistant can run tests directly instead of dictating meter positions, and the
human only has to look at LEDs or hold probes on the two or three points the MCU
cannot reach. A five-minute debugging loop becomes a five-second one.

**Flash before you solder the hard parts.** An MCU that enumerates is a working
instrument for every later stage; get it working first.

### Technique 1 — is this pin driven, or floating?

The most useful primitive. Read the pin twice, once with each internal pull:

```python
def probe(gpio):
    u = Pin(gpio, Pin.IN, Pin.PULL_UP).value()
    d = Pin(gpio, Pin.IN, Pin.PULL_DOWN).value()
    Pin(gpio, Pin.IN, None)          # clear the pull — see the LED trap below
    if u == 1 and d == 1: return "driven high"
    if u == 0 and d == 0: return "driven low"
    if u == 1 and d == 0: return "floating — nothing is driving it"
    return "inconsistent"
```

An internal pull is roughly 45 kΩ. Anything external that is stronger wins, so:

- A 10 kΩ external pull-up reads `driven high`.
- Another chip's output reads `driven high` or `driven low`.
- An unsoldered pin, or a chip that is not powered, reads `floating`.

This distinguishes "the resistor is missing" from "the resistor is fine but the chip
is dead" without touching a probe. On the reference board it found a missing 10 kΩ
pull-up in one run, and confirmed an interrupt line was floating rather than asserted
— which is what proved a sensor was not making contact.

**Watch out:** a floating input reads an arbitrary but often stable value. `0` on a
floating pin is not evidence of anything. Always run both pulls.

### Technique 2 — scan every GPIO pair for solder bridges

Drive one pin low, watch all the others with pull-ups. Any pin that follows is bridged
to it. This checks every pair in one pass and finds shorts that are invisible under
magnification, especially under fine-pitch headers.

```python
DRIVE = [...]   # pins safe to drive: no external driver on the net
WATCH = DRIVE + [...]   # plus read-only pins driven by other chips

for g in WATCH: Pin(g, Pin.IN, Pin.PULL_UP)
base = {g: Pin(g, Pin.IN, Pin.PULL_UP).value() for g in WATCH}
stuck = [g for g in WATCH if base[g] == 0]      # shorted to GND, or clamped

for g in DRIVE:
    for o in WATCH:
        if o != g: Pin(o, Pin.IN, Pin.PULL_UP)
    Pin(g, Pin.OUT, value=0)
    for o in WATCH:
        if o != g and o not in stuck and Pin(o, Pin.IN, Pin.PULL_UP).value() == 0:
            print("BRIDGE:", g, o)
    Pin(g, Pin.IN, Pin.PULL_UP)
```

Two rules:

- **Never drive a pin another chip also drives.** Contention can damage both. Put
  those in `WATCH` only.
- **Expect legitimate exceptions and whitelist them.** A pin feeding a BJT base
  through a series resistor reads low with a pull-up, because ~45 kΩ cannot overcome
  a base-emitter junction; it clamps around 0.75 V, below the logic threshold. That is
  the transistor working correctly. Record the reason next to the whitelist entry.

### Technique 3 — talk to a chip, do not just find it

An I²C scan proves an address acknowledges. It does not prove the chip works. Push
further: read a product ID, enable a sensor report, read live data. On the reference
board, reading 9.50 m/s² from an accelerometer proved in one number that all 28 pads
of an LGA package were connected, the crystal was oscillating, and the supply was
clean — none of which a scan would have shown.

## Failure catalogue

Real failures from real boards, with the symptom that identified each.

### A rail is shorted to ground

**Symptom:** ohms between a rail and ground reads tens of ohms or less, stable.
**Approach:** do not chase it with your eyes. Enumerate every component whose two
terminals are that rail and ground — that is your suspect list, usually 10–20 parts.
Then narrow by geometry: which pads on that list are closest together? On the
reference board the culprit was a 0.5 mm gap between the ground and supply pads of an
unpopulated footprint that had been pasted and reflowed with no chip on it. Solder
had bridged across an empty part.

**Prevention:** never paste a footprint you are not populating.

### A fine-pitch chip is offset by one pad

**Symptom:** the chip is soldered, nothing is shorted, but it does not respond at all
and its pins read as floating from the MCU side.
**Diagnosis:** in diode mode, red probe on ground, black probe on a net that connects
to that chip **and nothing else**. Every CMOS input has an ESD diode from ground to
the pin, so a connected pin reads 0.3–0.7 V, stable. `OL`, or a slow climb to a high
number, means the pin never reaches the die.

Choosing the net is the whole trick: it must not be shared with another chip, or you
will read that chip's ESD diode instead. Series resistors and unpopulated solder
jumpers are good probe points because they are large and often connect to exactly one
chip.

**Fix:** reflow with the correct alignment. Before applying heat, check all four
corners of the package: no pad may extend past the end of a row, and no pin may hang
off. A misalignment of one pitch is obvious once you look for it and invisible if you
do not.

### A part in the middle of a copper plane never reflowed

**Symptom:** small parts near the board edge soldered perfectly; one part in the
centre did not wet at all.
**Cause:** a hot plate heats through the board. A part sitting over a solid inner
copper plane in the middle of a 4-layer board is at the worst possible thermal
location — copper conducts the heat away faster than it arrives, so the joints never
reach liquidus.
**Fix:** preheat the whole board to ~150 °C first, then apply hot air from above. The
preheat is what removes the disadvantage; skipping it usually means a second failure.

### The board enumerates on one cable and not another

**Cause:** a USB-C source only supplies power after it detects the sink's 5.1 kΩ CC
pull-downs. A legacy A-to-C cable supplies VBUS unconditionally, so it hides a missing
or unsoldered CC resistor completely.
**Diagnosis:** flip the plug 180°. A C-to-C cable uses only one CC line, chosen by
orientation, so **works one way but not the other** means exactly one of the two
resistors is bad. Fails both ways means both, or the cable, or the source.
**Lesson:** a circuit you have never exercised is not a circuit you have tested. Note
which paths your tests actually covered.

### An LED glows faintly for no reason

**Cause:** a leftover internal pull-up. `Pin(g, Pin.IN)` on many ports does **not**
clear a previously configured pull; it only changes the mode. A ~45 kΩ pull-up feeds
roughly 30 µA into an LED, which modern parts render clearly visible.
**Fix:** `Pin(g, Pin.IN, None)`. Any script that enables pulls must explicitly clear
them on the way out.

### Connection drops whenever the board is touched

**Symptom:** USB disconnects mid-test, repeatedly, always while pressing on the board.
**Causes, in order:** a loose cable; a charge-only cable; cracked solder on the
connector's mechanical anchor tabs.
**Mitigation while testing:** never require the human to press on the board and read a
meter at the same time. Tape the part down, or clip a lead to a distant ground point
and touch only one place.

## Working with a human at the other end

Bring-up is a conversation with someone holding two probes.

- **One measurement per message.** A table of six checks produces one confused reply.
- **State the expected value before they measure**, so a wrong number is obvious
  immediately instead of after a round trip.
- **Give coordinates, not reference designators.** If the silkscreen has no `R21` on
  it, "R21" is useless. Say "the 0603 at 29.7 mm from the left edge, 22.7 mm from the
  top" — extract these from the board file (see `scripts/board_facts.py`).
- **Prefer one probe point over two.** Clip a wire to ground somewhere safe and have
  them touch a single pad, rather than bridging two adjacent holes where a slip shorts
  a supply.
- **When a reading contradicts your expectation, suspect your expectation first.**
  On the reference board, "not OL, therefore broken" was wrong three separate times:
  each rail had a protection or catch diode across it that legitimately conducts in
  one direction. Correct the criterion out loud and move on.
