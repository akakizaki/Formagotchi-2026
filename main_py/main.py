import random

import framebuf
from machine import I2C, Pin
import utime

from main_py.ssd1306 import SSD1306_I2C
from game.config import STARVING_THRESHOLD
from game.engine import Tamagotchi
import main_py.sprites as sprites

I2C_SDA_PIN = 0
I2C_SCL_PIN = 1
BTN_LEFT_PIN = 2
BTN_SELECT_PIN = 3
BTN_RIGHT_PIN = 4

DEBOUNCE_MS = 150
FRAME_MS = 50  # ~20 fps -- plenty for a stats screen, easy on the battery

OLED_W, OLED_H = 128, 64

MENU_ITEMS = ("Feed", "Clean", "Play", "Stats")
ICON_SLOT_W = OLED_W // len(MENU_ITEMS)
# Menu icons (Feed/Clean/Play/Stats) are printed statically on the case
# itself, at 4 fixed horizontal positions matching ICON_SLOT_W -- the
# screen only needs to point at which one is currently selected.
POINTER_ROW_H = 8
POINTER_H = 6  # upward-pointing triangle, tip at top, widening downward

# Layout below the pointer row. The Form 4 sprite (30x46) is nearly as tall
# as the whole screen once the pointer row is reserved, so the tama is
# bottom-anchored and the status line only appears when there's something
# to say (egg text / a transient message) rather than being permanently
# reserved.
STATUS_Y = POINTER_ROW_H + 2
TAMA_FLOOR_Y = 63  # tama sprites are bottom-aligned here, horizontally centered
POOP_X, POOP_Y = 2, STATUS_Y
POOP_SIZE, POOP_GAP = 5, 2
BUBBLE_X, BUBBLE_Y = 92, STATUS_Y  # top-right area, clear of the tama but not hugging the edge

HATCH_FLASH_MS = 500
MOOD_FLASH_MS = 1500
INTERACT_ANIM_MS = 900
ANIM_FRAME_MS = 400  # idle tama/bubble animation toggle speed
INTERACT_FRAME_MS = 150  # faster flicker for the action flourish

MESSAGES = {
    "hatched": lambda d: "Hi, %s!" % d,
    "fed": lambda d: "Yum!",
    "feed_blocked": lambda d: "Already full",
    "cleaned": lambda d: "All clean!" if d else "Tidied up",
    "clean_blocked": lambda d: "Nothing to clean",
    "play": lambda d: "*beep* happy!",
    "play_blocked": lambda d: "",
    "pooped": lambda d: "Resin spill!",
    "hungrier": lambda d: "Getting hungry",
    "sadder": lambda d: "Feeling sad...",
    "grew": lambda d: "Grew: %s!" % d,
    "shipped": lambda d: "Shipped out!",
}

# Which events flash the "happy"/"sad" mood bubble (dirty/hungry are level
# -triggered off current state instead -- see compute_bubble_mood).
HAPPY_EVENTS = ("fed", "cleaned", "play")
SAD_EVENTS = ("sadder",)


class Button:
    def __init__(self, pin_num):
        self.pin = Pin(pin_num, Pin.IN, Pin.PULL_UP)
        self._last_raw = 1
        self._last_press_ms = 0

    def pressed(self, now_ms):
        raw = self.pin.value()
        edge = self._last_raw == 1 and raw == 0
        self._last_raw = raw
        if edge and utime.ticks_diff(now_ms, self._last_press_ms) > DEBOUNCE_MS:
            self._last_press_ms = now_ms
            return True
        return False


def draw_menu_pointer(oled, menu_index):
    # Feed/Clean/Play/Stats icons live on the case itself, not the screen --
    # just draw a small up-arrow under whichever one is currently selected.
    cx = menu_index * ICON_SLOT_W + ICON_SLOT_W // 2
    for y in range(POINTER_H):
        w = 2 * y + 1
        oled.hline(cx - w // 2, y, w, 1)


def blit_sprite(oled, sprite, x, y):
    w, h, buf = sprite
    fb = framebuf.FrameBuffer(buf, w, h, framebuf.MONO_HLSB)
    oled.framebuf.blit(fb, x, y, 0)  # key=0 -- background stays transparent


def draw_tama_body(oled, tama, anim_frame, hatch_flash):
    if tama.is_egg:
        # No incubating-egg art yet -- tama-0 is the hatch moment itself,
        # not the wait beforehand. Keep a placeholder outline here.
        cx = OLED_W // 2
        oled.rect(cx - 8, TAMA_FLOOR_Y - 24, 16, 24, 1)
        return

    if hatch_flash:
        sprite = sprites.TAMA_HATCH
    else:
        frames = sprites.TAMA_STAGES[tama.stage_index]
        sprite = frames[anim_frame % len(frames)]

    w, h, _buf = sprite
    blit_sprite(oled, sprite, OLED_W // 2 - w // 2, TAMA_FLOOR_Y - h)


def draw_poop(oled, poop_count):
    for i in range(poop_count):
        oled.fill_rect(POOP_X + i * (POOP_SIZE + POOP_GAP), POOP_Y, POOP_SIZE, POOP_SIZE, 1)


def compute_bubble_mood(tama, now_ms, flash_mood, flash_until_ms):
    if utime.ticks_diff(flash_until_ms, now_ms) > 0:
        return flash_mood
    if tama.poop_count > 0:
        return "dirty"
    if tama.hunger < STARVING_THRESHOLD:
        return "hungry"
    return None


def draw_bubble(oled, mood, anim_frame):
    if mood is None:
        return
    frames = sprites.BUBBLES[mood]
    blit_sprite(oled, frames[anim_frame % len(frames)], BUBBLE_X, BUBBLE_Y)


def draw_interact(oled, action, anim_frame):
    frames = sprites.INTERACT[action]
    sprite = frames[anim_frame % len(frames)]
    w, h, _buf = sprite
    top = STATUS_Y + (OLED_H - STATUS_Y - h) // 2  # centered in the content area below the icon row
    blit_sprite(oled, sprite, OLED_W // 2 - w // 2, top)


def draw_bar(oled, x, y, label, value):
    oled.text(label, x, y)
    bar_x = x + 26
    bar_w = 96
    oled.rect(bar_x, y, bar_w, 8, 1)
    fill_w = int((bar_w - 2) * max(0, min(100, value)) / 100)
    if fill_w > 0:
        oled.fill_rect(bar_x + 1, y + 1, fill_w, 6, 1)


def draw_stats(oled, tama):
    oled.text((tama.name or "???")[:16], 0, 0)
    oled.text(tama.stage_name, 0, 10)
    draw_bar(oled, 0, 24, "Hun", tama.hunger)
    draw_bar(oled, 0, 38, "Cln", tama.clean_meter)
    draw_bar(oled, 0, 52, "Hap", tama.happiness)


def main():
    i2c = I2C(0, sda=Pin(I2C_SDA_PIN), scl=Pin(I2C_SCL_PIN), freq=400000)
    oled = SSD1306_I2C(OLED_W, OLED_H, i2c)

    btn_left = Button(BTN_LEFT_PIN)
    btn_select = Button(BTN_SELECT_PIN)
    btn_right = Button(BTN_RIGHT_PIN)

    tama = Tamagotchi(rng=random)  # MicroPython random has no Random class

    menu_index = 0
    show_stats = False
    message = ""
    message_until_ms = 0
    hatch_flash_until_ms = 0
    bubble_mood = None
    bubble_flash_until_ms = 0
    interact_action = None
    interact_until_ms = 0

    last_ms = utime.ticks_ms()

    while True:
        now_ms = utime.ticks_ms()
        dt = utime.ticks_diff(now_ms, last_ms) / 1000.0
        last_ms = now_ms

        if btn_left.pressed(now_ms):
            if not show_stats:
                menu_index = (menu_index - 1) % len(MENU_ITEMS)
        if btn_right.pressed(now_ms):
            if not show_stats:
                menu_index = (menu_index + 1) % len(MENU_ITEMS)
        if btn_select.pressed(now_ms):
            if show_stats:
                show_stats = False
            else:
                choice = MENU_ITEMS[menu_index]
                if choice == "Feed":
                    if tama.feed():
                        interact_action, interact_until_ms = "Feed", now_ms + INTERACT_ANIM_MS
                elif choice == "Clean":
                    if tama.clean():
                        interact_action, interact_until_ms = "Clean", now_ms + INTERACT_ANIM_MS
                elif choice == "Play":
                    if tama.play():
                        interact_action, interact_until_ms = "Play", now_ms + INTERACT_ANIM_MS
                elif choice == "Stats":
                    show_stats = True

        tama.update(dt)

        for ev, data in tama.drain_events():
            builder = MESSAGES.get(ev)
            if builder:
                message = builder(data)
                message_until_ms = now_ms + 2000
            if ev == "hatched":
                hatch_flash_until_ms = now_ms + HATCH_FLASH_MS
            elif ev in HAPPY_EVENTS:
                bubble_mood, bubble_flash_until_ms = "happy", now_ms + MOOD_FLASH_MS
            elif ev in SAD_EVENTS:
                bubble_mood, bubble_flash_until_ms = "sad", now_ms + MOOD_FLASH_MS

        oled.fill(0)
        if show_stats and not tama.is_egg:
            draw_stats(oled, tama)
        else:
            draw_menu_pointer(oled, menu_index)

            if utime.ticks_diff(interact_until_ms, now_ms) > 0:
                draw_interact(oled, interact_action, now_ms // INTERACT_FRAME_MS)
            else:
                show_message = utime.ticks_diff(message_until_ms, now_ms) > 0
                if show_message:
                    oled.text(message[:16], 0, STATUS_Y)
                elif tama.is_egg:
                    oled.text("Egg incubating", 4, STATUS_Y)

                anim_frame = now_ms // ANIM_FRAME_MS
                hatch_flash = utime.ticks_diff(hatch_flash_until_ms, now_ms) > 0
                draw_tama_body(oled, tama, anim_frame, hatch_flash)

                if not tama.is_egg:
                    draw_poop(oled, tama.poop_count)
                    mood = compute_bubble_mood(tama, now_ms, bubble_mood, bubble_flash_until_ms)
                    draw_bubble(oled, mood, anim_frame)
        oled.show()

        elapsed = utime.ticks_diff(utime.ticks_ms(), now_ms)
        if elapsed < FRAME_MS:
            utime.sleep_ms(FRAME_MS - elapsed)


main()
