"""Desktop simulator for the Formagotchi.

Runs the exact same `game` package that ships to the Pico, so mechanics
tuned here carry over directly. Rendering is placeholder geometry (no
final art yet) drawn at the OLED's native 128x64 resolution, scaled up.

Controls (mirrors the physical 3-button layout: Left / Select / Right):
    Left / Right arrows  -> move the menu cursor
    Space / Enter         -> confirm the selected menu item
    Esc / window close    -> quit
"""

import os
import random
import sys

import pygame

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from game.engine import Tamagotchi

OLED_W, OLED_H = 128, 64
SCALE = 6
WINDOW_W, WINDOW_H = OLED_W * SCALE, OLED_H * SCALE + 90

BG = (18, 18, 20)
SCREEN_BG = (12, 12, 14)
FG = (235, 235, 235)
DIM = (120, 120, 125)
ACCENT = (255, 140, 40)
POOP_COLOR = (120, 80, 40)
FOOD_COLORS = {
    "droplet_a": (80, 200, 240),
    "droplet_b": (240, 200, 80),
    "droplet_c": (200, 120, 240),
}

# Speed up simulated time for QA (e.g. `FORMAGOTCHI_SPEED=10 python3 sim/main.py`
# to blow through a full life cycle in under a minute without changing balance).
SPEED = float(os.environ.get("FORMAGOTCHI_SPEED", "1"))

MENU_ITEMS = ["Feed", "Clean", "Pet", "Stats"]

MESSAGES = {
    "hatched": lambda d: "An egg hatched! Say hi to %s" % d,
    "fed": lambda d: "Yum!",
    "feed_blocked": lambda d: "Already full.",
    "cleaned": lambda d: "All clean!" if d else "Tidied up a bit.",
    "clean_blocked": lambda d: "Nothing to clean.",
    "pet": lambda d: "*happy beep*",
    "pet_blocked": lambda d: "...",
    "pooped": lambda d: "Uh oh, resin spill!",
    "hungrier": lambda d: "Getting hungry...",
    "sadder": lambda d: "Feeling neglected...",
    "grew": lambda d: "Grew into %s!" % d,
    "shipped": lambda d: "%s shipped out to a customer!" % d,
}


def draw_tama(surface, tama, food_flash):
    cx, cy = OLED_W // 2 * SCALE, (OLED_H // 2 - 4) * SCALE

    if tama.is_egg:
        pygame.draw.ellipse(surface, FG, (cx - 10 * SCALE // 2, cy - 14 * SCALE // 2, 10 * SCALE, 14 * SCALE), 2)
        return

    radius = (10 + tama.stage_index * 4) * SCALE // 2
    pygame.draw.circle(surface, FG, (cx, cy), radius, 2)
    eye_dx = radius // 3
    eye_r = max(2, SCALE // 2)
    pygame.draw.circle(surface, FG, (cx - eye_dx, cy - eye_dx // 2), eye_r)
    pygame.draw.circle(surface, FG, (cx + eye_dx, cy - eye_dx // 2), eye_r)

    for i in range(tama.poop_count):
        px = cx - radius + i * (2 * radius // max(1, config_max_poop() - 1) if config_max_poop() > 1 else 0)
        pygame.draw.rect(surface, POOP_COLOR, (px, cy + radius + 6, 8 * SCALE // 3, 6 * SCALE // 3))

    if food_flash > 0 and tama.last_food:
        color = FOOD_COLORS.get(tama.last_food, ACCENT)
        pygame.draw.circle(surface, color, (cx + radius + 4 * SCALE, cy), 4 * SCALE)


def config_max_poop():
    from game import config
    return config.MAX_POOP


def draw_meter(surface, font, x, y, w, label, value, max_value, color):
    pygame.draw.rect(surface, DIM, (x, y, w, 10), 1)
    fill_w = int((w - 2) * max(0, min(1, value / max_value)))
    pygame.draw.rect(surface, color, (x + 1, y + 1, fill_w, 8))
    text = font.render("%s %d/%d" % (label, value, max_value), True, FG)
    surface.blit(text, (x, y - 14))


def main():
    pygame.init()
    caption = "Formagotchi (placeholder art)"
    if SPEED != 1:
        caption += "  [%gx speed]" % SPEED
    pygame.display.set_caption(caption)
    screen = pygame.display.set_mode((WINDOW_W, WINDOW_H))
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("menlo,consolas,monospace", 16)
    small_font = pygame.font.SysFont("menlo,consolas,monospace", 13)

    rng = random.Random()
    tama = Tamagotchi(rng=rng)

    menu_index = 0
    show_stats = False
    message = ""
    message_timer = 0.0
    food_flash = 0.0

    running = True
    while running:
        dt = clock.tick(60) / 1000.0 * SPEED

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                elif event.key in (pygame.K_LEFT, pygame.K_a):
                    menu_index = (menu_index - 1) % len(MENU_ITEMS)
                elif event.key in (pygame.K_RIGHT, pygame.K_d):
                    menu_index = (menu_index + 1) % len(MENU_ITEMS)
                elif event.key in (pygame.K_SPACE, pygame.K_RETURN):
                    choice = MENU_ITEMS[menu_index]
                    if choice == "Feed":
                        tama.feed()
                        food_flash = 0.6
                    elif choice == "Clean":
                        tama.clean()
                    elif choice == "Pet":
                        tama.pet()
                    elif choice == "Stats":
                        show_stats = not show_stats

        tama.update(dt)
        food_flash = max(0.0, food_flash - dt)
        message_timer = max(0.0, message_timer - dt)

        for ev, data in tama.drain_events():
            builder = MESSAGES.get(ev)
            if builder:
                message = builder(data)
                message_timer = 2.5

        screen.fill(BG)

        screen_rect = pygame.Rect(0, 0, WINDOW_W, OLED_H * SCALE)
        pygame.draw.rect(screen, SCREEN_BG, screen_rect)
        draw_tama(screen, tama, food_flash)

        if not tama.is_egg:
            title = font.render("%s  -  %s" % (tama.name, tama.stage_name), True, FG)
        else:
            title = font.render("Egg incubating...", True, FG)
        screen.blit(title, (10, 8))

        if show_stats and not tama.is_egg:
            draw_meter(screen, small_font, 10, OLED_H * SCALE - 70, WINDOW_W - 20, "Hunger", tama.hunger, 100, (240, 160, 60))
            draw_meter(screen, small_font, 10, OLED_H * SCALE - 44, WINDOW_W - 20, "Clean", tama.clean_meter, 100, (80, 200, 240))
            draw_meter(screen, small_font, 10, OLED_H * SCALE - 18, WINDOW_W - 20, "Happy", tama.happiness, 100, (240, 90, 140))

        menu_y = OLED_H * SCALE + 10
        for i, item in enumerate(MENU_ITEMS):
            color = ACCENT if i == menu_index else DIM
            label = font.render(item, True, color)
            screen.blit(label, (14 + i * (WINDOW_W // len(MENU_ITEMS)), menu_y))
            if i == menu_index:
                pygame.draw.rect(
                    screen, color,
                    (10 + i * (WINDOW_W // len(MENU_ITEMS)), menu_y - 4, WINDOW_W // len(MENU_ITEMS) - 8, 26), 2
                )

        if message_timer > 0:
            msg_surface = small_font.render(message, True, ACCENT)
            screen.blit(msg_surface, (10, WINDOW_H - 22))

        hint = small_font.render("<- -> select   space/enter confirm   esc quit", True, DIM)
        screen.blit(hint, (10, menu_y + 30))

        pygame.display.flip()

    pygame.quit()


if __name__ == "__main__":
    main()
