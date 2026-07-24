from machine import Pin
import time


try:
    led= Pin("LED", Pin.OUT)

except TypeError:
    led=Pin(25, Pin.OUT)


while True:
    led.toggle()
    time.sleep(0.5)