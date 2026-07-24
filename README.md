# Formagotchi-2026


## Layout

- [`game/`](game/) -- hardware-independent game logic (pure Python: state
  machine, meters, random events, growth). No wall-clock reads, no
  dataclasses/enum -- runs unmodified on both CPython and MicroPython.
  - `config.py` -- all tunable numbers (thresholds, decay rates, timers)
  - `names.py` -- random "Adjective Animal" name generator
  - `engine.py` -- the `Tamagotchi` state machine (`update(dt)`, `feed()`,
    `clean()`, `pet()`, `drain_events()`)
- [`sim/`](sim/) -- desktop pygame simulator for iterating on mechanics
  without touching hardware. Same `game` package, placeholder rendering.
- [`pico/`](pico/) -- MicroPython target for the actual device
  (`main.py` the game, `test_hardware.py` a standalone wiring check --
  see Testing below).

Art in both `sim/` and `pico/` is placeholder geometry (circles/rects) --
swap in real sprites once art is ready; nothing else needs to change. On
the Pico, `draw_tama()` in `pico/main.py` is the one place that draws the
creature -- when real art is ready it'll need converting to packed 1-bit
`framebuf` bytes first (MicroPython has no built-in image loader like
CircuitPython's `OnDiskBitmap`); ask if you want that conversion script
built once art exists.

## Desktop simulator

```
pip install -r sim/requirements.txt
python3 sim/main.py
```

Controls: Left/Right arrows move the menu cursor (Feed / Clean / Pet /
Stats), Space or Enter confirms, Esc quits. This mirrors the 3-button
layout the physical device uses, so the interaction model carries over
directly.

To QA a full life cycle without waiting ~10 real minutes, speed up
simulated time without touching balance config:
```
FORMAGOTCHI_SPEED=20 python3 sim/main.py
```

## Testing on the Pico

Before trusting the full game on new/rewired hardware, run the standalone
bring-up check first -- it doesn't import any game logic, so a wiring
problem can't be mistaken for a game bug:
```
mpremote connect auto run pico/test_hardware.py
```
(or open it in Thonny and hit Run). It scans the I2C bus and prints any
addresses found (should include 0x3C or 0x3D -- if not, check SDA/GP0,
SCL/GP1, and OLED power), draws a test pattern to confirm the screen is
alive, then prints LEFT/SELECT/RIGHT to the REPL as you press each button
so you can confirm wiring before the debounce logic is in the loop. If the
OLED turns out to answer at 0x3D instead of 0x3C, pass `addr=0x3D` to
`SSD1306_I2C(...)` in both `pico/main.py` and `pico/test_hardware.py`.

Once that's confirmed, flash the real game (steps below) and play through
at least one full hatch -> Form 1 -> ... -> shipped cycle, checking that
button presses register promptly, the poop/hunger/sadness timers fire
(watch the bottom message line), and a new egg appears right after
shipping.

## Hardware target: Pico 2 (W) + SSD1306 OLED + 3 buttons

Parts (from your list):
- Raspberry Pi Pico 2 W
- AITRIP 0.96" SSD1306 128x64 I2C OLED
- 3x tactile push buttons
- LiPo battery + TP4056 charger (power only, not touched by software)

### Wiring

| Component        | Pico 2 W pin |
|-------------------|--------------|
| OLED SDA          | GP0          |
| OLED SCL          | GP1          |
| OLED VCC          | 3V3 (OUT)    |
| OLED GND          | GND          |
| Button LEFT       | GP2 -> GND   |
| Button SELECT     | GP3 -> GND   |
| Button RIGHT      | GP4 -> GND   |

Buttons use the Pico's internal pull-ups (configured in code) -- wire each
button between its GPIO pin and GND directly, no external resistor needed.
Left/Right move the menu cursor, Select confirms; same menu order as the
simulator (Feed / Clean / Pet / Stats).

### Flashing

1. Flash MicroPython for the Pico 2 (RP2350) from
   https://micropython.org/download/RPI_PICO2_W/ if you haven't already.
2. Copy these onto the Pico's filesystem, preserving the `game/` folder:
   - `pico/main.py` -> `main.py` (MicroPython auto-runs this on boot)
   - `pico/ssd1306.py` -> `ssd1306.py`
   - `game/` -> `game/` (the whole folder, all 4 files)

   Using `mpremote` (installed via `pip install mpremote`):
   ```
   mpremote connect auto fs cp pico/ssd1306.py :ssd1306.py
   mpremote connect auto fs cp -r game :game
   mpremote connect auto fs cp pico/main.py :main.py
   mpremote connect auto reset
   ```
   (Thonny works too: File > Save As > Raspberry Pi Pico, same target paths.)

3. Power-cycle or reset -- the OLED should show "Egg incubating" and hatch
   into Form 1 after a few seconds.

The `pico/ssd1306.py` driver hasn't been run against real hardware in this
session (no Pico attached here) -- it follows the standard MicroPython
SSD1306 I2C driver shape, but verify on your actual board before relying on
it, and double check your module's I2C address (0x3C is assumed; some
boards ship as 0x3D).

## Game mechanics

- **Egg -> hatch**: new egg incubates for a few seconds, then hatches into
  Form 1 with a random "Adjective Animal" name and 0 happiness.
- **Feed**: raises happiness and hunger; blocked if already full.
- **Clean**: cleaning up an actual resin spill is the bigger happiness
  bump; general tidying when there's no mess is a smaller, rate-limited
  bump (so it can't be spammed for free happiness).
- **Pet**: small happiness bump, has a short cooldown to smooth out
  button-bounce/spam.
- **Random events**: on independent random timers, the Tama poops (resin
  spill), gets hungrier, and -- if left hungry, dirty, or unpetted too
  long -- gets sadder (happiness drains).
- **Growth**: reaching that stage's happiness threshold advances Form N ->
  Form N+1, resetting happiness to 0. Thresholds are configurable per stage
  in `config.py`.
- **Shipping**: growing out of Form 4 doesn't kill the Tama -- it "ships
  out to a customer," and a new egg appears immediately.
- **Stats screen**: name, stage, and hunger/clean/happy meters.

Sound (happy/sad beeps) was intentionally left out of this pass -- there's
an event stream (`Tamagotchi.drain_events()`) both front ends already
consume for on-screen messages, so wiring a piezo buzzer to specific event
types later is a small addition, not a redesign.
