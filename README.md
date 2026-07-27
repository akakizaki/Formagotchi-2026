# Formagotchi-2026

A Formlabs-flavored Tamagotchi for a Raspberry Pi Pico 2 (W) keychain build.
Life stages are named after the printer line -- **Form 1 -> Form 2 -> Form
4** -- and instead of dying, a fully-grown Form 4 "ships out to a customer"
and a new egg appears. "Poop" is a resin spill; food is resin; the third
menu action is "Play" (shown as using a laptop, not literal petting).

Target playtime is a full life cycle (egg through shipped) in roughly 10
minutes for a player who feeds/cleans/plays every 15-20 seconds or so. All
balance numbers live in [`game/config.py`](game/config.py) -- tune freely.

## Layout

Everything needed to run this is 8 files:

- [`main_py/`](main_py/) -- the Pico deployment target (MicroPico project
  folder; see below for why it's called this and not `pico/`).
  - `main.py` -- the game; MicroPython auto-runs this filename
  - `ssd1306.py` -- vendored I2C OLED driver
  - `sprites.py` -- generated, see `tools/convert_sprites.py` below
- [`game/`](game/) -- hardware-independent game logic (pure Python: state
  machine, meters, random events, growth). No wall-clock reads, no
  dataclasses/enum.
  - `config.py` -- all tunable numbers (thresholds, decay rates, timers)
  - `names.py` -- random "Adjective Animal" name generator
  - `engine.py` -- the `Tamagotchi` state machine (`update(dt)`, `feed()`,
    `clean()`, `play()`, `drain_events()`)

Everything else supports the two above but never runs on the device itself:

- [`assets/`](assets/) -- source art (PNG, white silhouette on transparent
  alpha, no anti-aliasing/gray -- that's what makes them convert losslessly
  to 1-bit for the OLED). Egg-hatch (`tama-0`), 3 growth stages with 2-frame
  idle animation each (`tama-1-*` = Form 1, `tama-2-*` = Form 2,
  `tama-3-form4-*` = Form 4 -- there's no Form 3 art, that's intentional),
  4 mood speech bubbles x2 frames (`bubble-{happy,sad,hungry,dirty}-*`),
  and 3 action animations x2 frames (`interact-{feed-resin,clean-ipa,
  play-laptop}-*`).
- [`tools/convert_sprites.py`](tools/convert_sprites.py) -- desktop-only
  (needs Pillow), converts `assets/*.png` into `main_py/sprites.py`.
  MicroPython has no PNG decoder, so art has to be pre-packed into raw
  1-bit `framebuf` bytes and committed as generated source. **Re-run this
  after any art changes** (`pip install pillow && python3
  tools/convert_sprites.py`) -- don't hand-edit `main_py/sprites.py`.

## Flashing to the Pico

1. Flash MicroPython for the Pico 2 (RP2350) from
   https://micropython.org/download/RPI_PICO2_W/ if you haven't already.
2. Copy these onto the Pico's filesystem, preserving the `game/` folder:
   - `main_py/main.py` -> `main.py` (MicroPython auto-runs this on boot)
   - `main_py/ssd1306.py` -> `ssd1306.py`
   - `main_py/sprites.py` -> `sprites.py`
   - `game/` -> `game/` (the whole folder, all 4 files)

   Using `mpremote` (installed via `pip install mpremote`):
   ```
   mpremote connect auto fs cp main_py/ssd1306.py :ssd1306.py
   mpremote connect auto fs cp main_py/sprites.py :sprites.py
   mpremote connect auto fs cp -r game :game
   mpremote connect auto fs cp main_py/main.py :main.py
   mpremote connect auto reset
   ```
   (Thonny/VS Code+MicroPico work too -- same target paths on the device.)

   **Note on VS Code's MicroPico extension:** its "Upload Project to Pico"
   command uploads `main_py/`'s own contents to the device root, but
   `game/` lives outside `main_py/` -- that command alone will **not** copy
   `game/`. Either drag `game/` over separately, or use the `mpremote`
   commands above which cover everything in one go.

3. Power-cycle or reset -- the OLED should show "Egg incubating" and hatch
   into Form 1 after a few seconds.

The `main_py/ssd1306.py` driver follows the standard MicroPython SSD1306
I2C driver shape; double-check your module's I2C address if the screen
stays blank (0x3C is assumed in `main_py/main.py`; some boards ship as
0x3D -- `i2c.scan()` from the REPL will tell you which).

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
Left/Right move the menu cursor, Select confirms. Feed/Clean/Play/Stats
labels are printed on the case itself rather than on the OLED -- the screen
just shows a small up-arrow pointing at whichever one is currently
selected.

## Why `main_py/` and not `pico/`

Earlier passes at this project used a `pico/` folder. A teammate's commit
consolidated everything into `main_py/` instead, since that's the folder
name VS Code's MicroPico extension expects as its "project root" (the
target of its one-click "Upload Project to Pico" command) -- see
`main_py/README.md`. `main_py/` is the canonical Pico deployment target;
don't recreate a `pico/` folder.

## Game mechanics

- **Egg -> hatch**: new egg incubates for a few seconds (placeholder
  outline -- there's no dedicated incubating-egg art, `tama-0` is the hatch
  moment itself), then hatches into Form 1 with a random "Adjective Animal"
  name and 0 happiness. `tama-0` flashes briefly at the hatch moment before
  the Form 1 idle animation takes over.
- **Feed**: raises happiness and hunger; blocked if already full. Plays the
  `interact-feed-resin` animation.
- **Clean**: cleaning up an actual resin spill is the bigger happiness
  bump; general tidying when there's no mess is a smaller, rate-limited
  bump (so it can't be spammed for free happiness). Plays
  `interact-clean-ipa`.
- **Play**: small happiness bump, has a short cooldown to smooth out
  button-bounce/spam. Plays `interact-play-laptop`.
- **Random events**: on independent random timers, the Tama poops (resin
  spill), gets hungrier, and -- if left hungry, dirty, or unplayed-with too
  long -- gets sadder (happiness drains).
- **Mood speech bubble**: shows in the top-right corner. "Happy" flashes
  briefly after a successful Feed/Clean/Play; "sad" flashes briefly after a
  neglect-driven happiness drain; otherwise "dirty" shows continuously
  while poop is present, else "hungry" shows continuously while hunger is
  low (dirty takes priority over hungry if both are true).
- **Growth**: reaching that stage's happiness threshold advances Form 1 ->
  Form 2 -> Form 4, resetting happiness to 0. Thresholds are configurable
  per stage in `config.py` (each must stay <= 100 -- happiness is capped
  there, so a higher threshold would be unreachable).
- **Shipping**: growing out of Form 4 doesn't kill the Tama -- it "ships
  out to a customer," and a new egg appears immediately.
- **Stats screen**: name, stage, and hunger/clean/happy meters (still
  placeholder bars, no dedicated art for this screen).

Sound (happy/sad beeps) was intentionally left out of this pass -- there's
an event stream (`Tamagotchi.drain_events()`) main.py already consumes for
on-screen feedback, so wiring a piezo buzzer to specific event types later
is a small addition, not a redesign.
