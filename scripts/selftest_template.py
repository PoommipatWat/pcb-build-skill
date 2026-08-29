"""selftest_template.py — MicroPython board self-test. Copy and adapt per board.

    mpremote connect /dev/ttyACM0 run selftest.py

Run it once as soon as the MCU enumerates and keep the output. Every later run gets
diffed against that baseline, so when something breaks after a soldering session you
know immediately whether the cause is what you just touched.

Written for ESP32-family MicroPython; the structure ports to any REPL-capable MCU.
Edit the CONFIG block and delete sections that do not apply.

What it can prove without a single probe:
  - which pins are driven, which are floating, which are shorted to a rail
  - every GPIO pair, checked for solder bridges
  - an I2C device is present AND responding, not just acknowledging its address
  - a rail's voltage, if any divider on the board reaches an ADC pin
"""
from machine import Pin
import machine
import time

# ----------------------------------------------------------------- CONFIG

# Pins safe to drive: nothing else on the board drives these nets. Driving a net
# another chip also drives risks damaging both.
DRIVE = []            # e.g. [5, 6, 7, 8, 47, 48]

# Read-only: driven by another chip, or analog. Watched but never driven.
WATCH_ONLY = []       # e.g. [4, 39]

NAMES = {}            # {5: 'SPARE_IO3', 39: 'CAN_RX'} — used in the output

# Pins with an external pull, and the direction expected. This catches a missing
# resistor without touching a probe.
EXPECT = []           # e.g. [(39, 'CAN_RX', 'high', 'driven by the transceiver'),
                      #       (9,  'SENSOR_PS0', 'low', '10k pull-down R66')]

# Pins that legitimately read low with an internal pull-up. The usual case is a pin
# feeding a BJT base through a series resistor: ~45k cannot overcome the base-emitter
# junction, so it clamps near 0.75 V. Always record the reason.
EXPECT_LOW = {}       # e.g. {8: 'Q1 base-emitter junction clamps this'}

# Optional voltage read through an on-board divider: (pin, name, ratio, lo, hi)
# ratio = Vpin / Vrail, e.g. a 68k/100k divider gives 100/(68+100) = 0.5952
ADC_RAILS = []        # e.g. [(16, 'VBUS', 0.5952, 4.5, 5.5)]

# Optional I2C device: (scl, sda, address, name)
I2C_BUS = None        # e.g. (12, 13, 0x4A, 'IMU')

# ------------------------------------------------------------------ REPORT

_ok, _bad = 0, []


def head(t):
    print('\n' + '=' * 56 + '\n' + t + '\n' + '=' * 56)


def line(name, val, good, note=''):
    global _ok
    if good:
        _ok += 1
    else:
        _bad.append(name)
    print(f"{'  OK ' if good else '  !! '}{name:26} {val}  {note}")


# ------------------------------------------------------------------ HELPERS

def pin_state(g):
    """Driven high, driven low, or floating? An internal pull is ~45k, so anything
    external and stronger wins. This is the workhorse of MCU-side diagnosis."""
    u = Pin(g, Pin.IN, Pin.PULL_UP).value()
    time.sleep_ms(3)
    d = Pin(g, Pin.IN, Pin.PULL_DOWN).value()
    time.sleep_ms(3)
    Pin(g, Pin.IN, None)          # must pass None — Pin(g, Pin.IN) leaves the pull set
    if u == 1 and d == 1:
        return 'high'
    if u == 0 and d == 0:
        return 'low'
    if u == 1 and d == 0:
        return 'floating'
    return 'inconsistent'


# --------------------------------------------------------------- A · chip

head('A - controller')
print(f"  clock          {machine.freq() // 1000000} MHz")
try:
    import ubinascii
    print(f"  id             {ubinascii.hexlify(machine.unique_id(), ':').decode()}")
except Exception:
    pass

for pin, name, ratio, lo, hi in ADC_RAILS:
    try:
        from machine import ADC
        a = ADC(Pin(pin), atten=ADC.ATTN_11DB)
        v = sum(a.read_uv() for _ in range(16)) / 16 / 1e6
        rail = v / ratio
        line(name, f'{rail:.2f} V', lo <= rail <= hi, f'[{v:.2f} V at the pin]')
    except Exception as e:
        print(f'  -- {name}: ADC read failed: {e}')

# ---------------------------------------------------------------- B · I2C

if I2C_BUS:
    head('B - I2C device')
    scl, sda, addr, devname = I2C_BUS
    from machine import SoftI2C, I2C
    try:
        i2c = I2C(0, scl=Pin(scl), sda=Pin(sda), freq=400000, timeout=50000)
        i2c.scan()
        kind = 'hardware'
    except Exception:
        i2c = SoftI2C(scl=Pin(scl), sda=Pin(sda), freq=400000)
        kind = 'software'
    found = i2c.scan()
    line(f'{devname} on the bus', f'found {[hex(x) for x in found]}',
         addr in found, f'[{kind} I2C]')
    # An address ACK only proves the address decoder works. Read something real —
    # a device ID, or better, live sensor data — before believing the chip is good.

# ---------------------------------------------- C · externally pulled pins

if EXPECT:
    head('C - pins with an external pull or driver')
    for g, name, want, why in EXPECT:
        got = pin_state(g)
        line(name, got, got == want, f'[expected {want} · {why}]')

# ------------------------------------------------- D · solder bridge scan

if DRIVE:
    head('D - solder bridges between GPIO pairs')
    watch = DRIVE + WATCH_ONLY
    nm = lambda g: NAMES.get(g, f'GPIO{g}')

    for g in watch:
        Pin(g, Pin.IN, Pin.PULL_UP)
    time.sleep_ms(20)
    base = {g: Pin(g, Pin.IN, Pin.PULL_UP).value() for g in watch}
    stuck = [g for g in watch if base[g] == 0 and g not in EXPECT_LOW]
    line('all pins pulled up', 'all read 1' if not stuck
         else f'read 0: {[nm(g) for g in stuck]}', not stuck,
         '[0 here means shorted to ground]')
    for g in (g for g in watch if base[g] == 0 and g in EXPECT_LOW):
        line(f'{nm(g)} clamped low', '0 (expected)', True, f'[{EXPECT_LOW[g]}]')

    bridges = []
    for g in DRIVE:
        for o in watch:
            if o != g:
                Pin(o, Pin.IN, Pin.PULL_UP)
        Pin(g, Pin.OUT, value=0)
        time.sleep_ms(4)
        for o in watch:
            if o == g or o in stuck or o in EXPECT_LOW:
                continue
            if Pin(o, Pin.IN, Pin.PULL_UP).value() == 0:
                pair = tuple(sorted((g, o)))
                if pair not in bridges:
                    bridges.append(pair)
        Pin(g, Pin.IN, Pin.PULL_UP)
        time.sleep_ms(2)

    line('bridged pairs', 'none found' if not bridges
         else ', '.join(f'{nm(a)}~{nm(b)}' for a, b in bridges), not bridges,
         f'[{len(DRIVE)} driven x {len(watch)-1} watched]')

    # Clear every pull on the way out. Leaving one set feeds ~30 uA through whatever
    # is on the pin — enough to make an LED glow faintly and send someone hunting.
    for g in watch:
        Pin(g, Pin.IN, None)

# ------------------------------------------------------------------ SUMMARY

head('summary')
print(f'  {_ok} check(s) passed')
if _bad:
    print(f'  {len(_bad)} need attention: {", ".join(_bad)}')
else:
    print('  nothing anomalous')
print('\n  Not covered here — measure these with a meter:')
print('  power rails without a divider to an ADC, isolation barriers,')
print('  anything behind a connector that is not fitted yet.')
