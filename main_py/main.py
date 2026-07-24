

import random

from machine import I2C, Pin
import utime

from pico.ssd1306 import SSD1306_I2C
from game.engine import Tamagotchi

I2C_SDA_PIN = 0
I2C_SCL_PIN = 1
BTN_LEFT_PIN = 2
BTN_SELECT_PIN = 3
BTN_RIGHT_PIN = 4

DEBOUNCE_MS = 150
FRAME_MS = 50  # ~20 fps -- plenty for a stats screen, easy on the battery

MENU_ITEMS = ("Feed", "Clean", "Pet", "Stats")
ICON_SLOT_W = 128 // len(MENU_ITEMS)
ICON_ROW_H = 10

MESSAGES = {
    "hatched": lambda d: "Hi, %s!" % d,
    "fed": lambda d: "Yum!",
    "feed_blocked": lambda d: "Already full",
    "cleaned": lambda d: "All clean!" if d else "Tidied up",
    "clean_blocked": lambda d: "Nothing to clean",
    "pet": lambda d: "*beep* happy!",
    "pet_blocked": lambda d: "",
    "pooped": lambda d: "Resin spill!",
    "hungrier": lambda d: "Getting hungry",
    "sadder": lambda d: "Feeling sad...",
    "grew": lambda d: "Grew: %s!" % d,
    "shipped": lambda d: "Shipped out!",
}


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


def draw_icon(oled, name, cx, cy):
    # Placeholder glyphs -- swap for real icon sprites once art is ready.
    r = 3
    if name == "Feed":
        oled.ellipse(cx, cy, r, r, 1, True)
    elif name == "Clean":
        oled.rect(cx - r, cy - r, r * 2, r * 2, 1)
    elif name == "Pet":
        oled.fill_rect(cx - 1, cy - r, 2, r * 2, 1)
        oled.fill_rect(cx - r, cy - 1, r * 2, 2, 1)
    else:  # Stats
        for j in range(3):
            oled.hline(cx - r, cy - r + j * 3, r * 2, 1)


def draw_menu_icons(oled, menu_index):
    for i, item in enumerate(MENU_ITEMS):
        slot_x = i * ICON_SLOT_W
        draw_icon(oled, item, slot_x + ICON_SLOT_W // 2, ICON_ROW_H // 2)
        if i == menu_index:
            oled.rect(slot_x + 2, 0, ICON_SLOT_W - 4, ICON_ROW_H, 1)


def draw_tama(oled, tama, food_flash):
    cx, cy = 64, 36
    if tama.is_egg:
        oled.rect(cx - 8, cy - 12, 16, 24, 1)
        return

    size = 12 + tama.stage_index * 6
    oled.fill_rect(cx - size // 2, cy - size // 2, size, size, 1)
    oled.fill_rect(cx - size // 4 - 1, cy - size // 4, 2, 2, 0)
    oled.fill_rect(cx + size // 4 - 1, cy - size // 4, 2, 2, 0)

    for i in range(tama.poop_count):
        oled.fill_rect(4 + i * 10, 54, 6, 5, 1)

    if food_flash:
        oled.fill_rect(cx + size // 2 + 6, cy - 3, 6, 6, 1)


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
    oled = SSD1306_I2C(128, 64, i2c)

    btn_left = Button(BTN_LEFT_PIN)
    btn_select = Button(BTN_SELECT_PIN)
    btn_right = Button(BTN_RIGHT_PIN)

    tama = Tamagotchi(rng=random)  # MicroPython random has no Random class

    menu_index = 0
    show_stats = False
    message = ""
    message_until_ms = 0
    food_flash_until_ms = 0

    last_ms = utime.ticks_ms()

    blink = Pin("LED", Pin.OUT)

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
                    tama.feed()
                    food_flash_until_ms = now_ms + 500
                elif choice == "Clean":
                    tama.clean()
                elif choice == "Pet":
                    tama.pet()
                elif choice == "Stats":
                    show_stats = True

        tama.update(dt)

        for ev, data in tama.drain_events():
            builder = MESSAGES.get(ev)
            if builder:
                message = builder(data)
                message_until_ms = now_ms + 2000

        oled.fill(0)
        if show_stats and not tama.is_egg:
            draw_stats(oled, tama)
        else:
            draw_menu_icons(oled, menu_index)

            show_message = utime.ticks_diff(message_until_ms, now_ms) > 0
            if show_message:
                oled.text(message[:16], 0, 12)
            elif tama.is_egg:
                oled.text("Egg incubating", 4, 12)
            else:
                oled.text("%s %s" % (tama.name[:9], tama.stage_name), 0, 12)

            food_flash = utime.ticks_diff(food_flash_until_ms, now_ms) > 0
            draw_tama(oled, tama, food_flash)
        oled.show()

        elapsed = utime.ticks_diff(utime.ticks_ms(), now_ms)
        if elapsed < FRAME_MS:
            utime.sleep_ms(FRAME_MS - elapsed)


main()
