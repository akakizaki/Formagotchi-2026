from machine import Pin
from time import sleep

class Blink:
    def __init__(self, pin_name = "LED"):
        self.led = Pin(pin_name, Pin.OUT)

    def blink(self):
        self.led.toggle()
        # 2 Hz blink => period is 0.5 s, so toggle every 0.25 s for 50% duty cycle.
        sleep(0.25)

blink = Blink()

while True:
    blink.blink()