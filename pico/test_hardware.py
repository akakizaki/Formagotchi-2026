"""Standalone hardware bring-up check -- run this BEFORE main.py the first
time you wire things up. It does not import the game at all, so a wiring
mistake here can't be confused with a game-logic bug.

Usage (via Thonny "Run current script", or `mpremote run pico/test_hardware.py`):
    1. Confirms the OLED responds on I2C and prints its address.
    2. Draws a test pattern + text to the OLED so you can confirm it's alive.
    3. Loops printing LEFT / SELECT / RIGHT as you press each button, so you
       can confirm wiring + pin numbers before trusting the debounce logic.

Press Ctrl-C in the REPL to stop.
"""

from machine import I2C, Pin
import utime

from ssd1306 import SSD1306_I2C

I2C_SDA_PIN = 0
I2C_SCL_PIN = 1
BTN_LEFT_PIN = 2
BTN_SELECT_PIN = 3
BTN_RIGHT_PIN = 4

i2c = I2C(0, sda=Pin(I2C_SDA_PIN), scl=Pin(I2C_SCL_PIN), freq=400000)
addrs = i2c.scan()
print("I2C devices found:", [hex(a) for a in addrs])
if not addrs:
    print("!! Nothing found. Check SDA/SCL wiring and that the OLED has power.")
elif 0x3C not in addrs and 0x3D not in addrs:
    print("!! Found devices, but none at the usual SSD1306 addresses (0x3C/0x3D).")
    print("!! Update SSD1306_I2C(..., addr=...) in main.py to match what's above.")

addr = 0x3C if 0x3C in addrs else (addrs[0] if addrs else 0x3C)
oled = SSD1306_I2C(128, 64, i2c, addr=addr)
oled.fill(0)
oled.text("HW TEST OK" if addrs else "NO I2C DEVICE", 0, 0)
oled.rect(0, 16, 128, 47, 1)
oled.text("press buttons", 8, 24)
oled.text("to test wiring", 4, 36)
oled.show()

left = Pin(BTN_LEFT_PIN, Pin.IN, Pin.PULL_UP)
select = Pin(BTN_SELECT_PIN, Pin.IN, Pin.PULL_UP)
right = Pin(BTN_RIGHT_PIN, Pin.IN, Pin.PULL_UP)

print("Watching buttons on GP%d (left) / GP%d (select) / GP%d (right)."
      % (BTN_LEFT_PIN, BTN_SELECT_PIN, BTN_RIGHT_PIN))
print("Press each one -- Ctrl-C to stop.")

last = {"left": 1, "select": 1, "right": 1}
while True:
    for name, pin in (("left", left), ("select", select), ("right", right)):
        raw = pin.value()
        if last[name] == 1 and raw == 0:
            print("%s PRESSED" % name.upper())
        last[name] = raw
    utime.sleep_ms(20)
