# Formagotchi-2026

See the [top-level README](../README.md) for the full project overview
(game mechanics, wiring, the art pipeline).

## Project location

This is the MicroPico project folder -- everything in here gets uploaded
to the Pico's root by the command below. `main.py`, `ssd1306.py`, and
`sprites.py` are all self-contained here.

**One thing this folder does NOT contain: `game/`.** The shared game-logic
package lives at the repo root (`../game/`) instead. That means:

## Uploading to Raspberry Pi Pico 2W (VS Code + MicroPico)

1. Open this repository in VS Code.
2. Install the **MicroPico** extension.
3. Connect the Pico 2W by USB.
4. Open the command palette (`Ctrl+Shift+P`) and run **MicroPico: Configure Project** if this is your first upload.
5. From the command palette, run **MicroPico: Upload Project to Pico** to upload the contents of `main_py`.
6. **Separately drag `../game/` onto the device root too** -- step 5 alone
   won't copy it, since it lives outside this folder. Without it, `main.py`
   will fail on boot with `ImportError: no module named 'game'`.

After upload, `main.py` in this folder will run on the Pico.

If art in `../assets/` changes, regenerate `sprites.py` before uploading:
`pip install pillow && python3 ../tools/convert_sprites.py`.

