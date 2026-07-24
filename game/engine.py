"""Hardware-independent Tamagotchi game logic.

No wall-clock reads, no dataclasses/enum, no f-string-only tricks beyond
what MicroPython supports -- this module runs unmodified on CPython (the
desktop simulator) and on MicroPython (the Pico). Callers own time: drive
the simulation with update(dt_seconds) every frame/tick.
"""

import random

from . import config
from .names import generate_name

# Event names pushed to Tamagotchi.events / returned by drain_events().
# Plain strings rather than enum.Enum for MicroPython portability.
EVENT_HATCHED = "hatched"
EVENT_FED = "fed"
EVENT_FEED_BLOCKED = "feed_blocked"
EVENT_CLEANED = "cleaned"
EVENT_CLEAN_BLOCKED = "clean_blocked"
EVENT_PET = "pet"
EVENT_PET_BLOCKED = "pet_blocked"
EVENT_POOPED = "pooped"
EVENT_HUNGRIER = "hungrier"
EVENT_SAD = "sadder"
EVENT_GREW = "grew"
EVENT_SHIPPED = "shipped"


def _rand_range(rng, lo, hi):
    return lo + rng.random() * (hi - lo)


def _clamp(value, lo, hi):
    return max(lo, min(hi, value))


class Tamagotchi:
    def __init__(self, rng=None):
        # rng only needs .random() -> float in [0,1) and .randint(a, b).
        # On MicroPython, random.Random doesn't exist -- pass the `random`
        # module itself (module-level random()/randint() satisfy the same
        # shape). Defaulting to random.Random() only works on CPython.
        self._rng = rng if rng is not None else random.Random()
        self.events = []
        self._new_egg()

    # ---- lifecycle ---------------------------------------------------

    def _new_egg(self):
        self.name = None
        self.stage_index = -1  # -1 == egg, 0..N-1 == Form 1..Form N
        self.hunger = config.METER_MAX
        self.clean_meter = config.METER_MAX
        self.happiness = 0
        self.poop_count = 0
        self.last_food = None

        self._hatch_timer = config.HATCH_TIME_SEC
        self._time_since_pet = 0.0
        self._sadness_timer = config.SADNESS_TICK_SEC
        self._pet_cooldown = 0.0
        self._clean_cooldown = 0.0
        self._poop_timer = _rand_range(self._rng, *config.POOP_INTERVAL_RANGE_SEC)
        self._hunger_timer = _rand_range(self._rng, *config.HUNGER_DECAY_INTERVAL_RANGE_SEC)

    @property
    def is_egg(self):
        return self.stage_index < 0

    @property
    def stage_name(self):
        if self.is_egg:
            return "Egg"
        return config.STAGE_NAMES[self.stage_index]

    def _hatch(self):
        self.stage_index = 0
        self.name = generate_name(self._rng)
        self.happiness = 0
        self.events.append((EVENT_HATCHED, self.name))

    def _grow_up(self):
        if self.stage_index == config.NUM_GROWTH_STAGES - 1:
            self.events.append((EVENT_SHIPPED, self.name))
            self._new_egg()
            return
        self.stage_index += 1
        self.happiness = 0
        self.events.append((EVENT_GREW, self.stage_name))

    def _maybe_grow_up(self):
        threshold = config.HAPPINESS_THRESHOLDS[self.stage_index]
        if self.happiness >= threshold:
            self._grow_up()

    def _adjust_happiness(self, delta):
        self.happiness = _clamp(self.happiness + delta, config.METER_MIN, config.METER_MAX)

    # ---- player actions ------------------------------------------------

    def feed(self):
        if self.is_egg:
            return False
        if self.hunger >= config.METER_MAX:
            self.events.append((EVENT_FEED_BLOCKED, None))
            return False
        self.hunger = _clamp(self.hunger + config.FEED_HUNGER_GAIN, config.METER_MIN, config.METER_MAX)
        self._adjust_happiness(config.FEED_HAPPINESS_GAIN)
        self.last_food = config.FOOD_SPRITES[self._rng.randint(0, len(config.FOOD_SPRITES) - 1)]
        self.events.append((EVENT_FED, self.last_food))
        self._maybe_grow_up()
        return True

    def clean(self):
        if self.is_egg:
            return False
        if self.poop_count > 0:
            self.poop_count = 0
            self.clean_meter = config.METER_MAX
            self._adjust_happiness(config.CLEAN_POOP_HAPPINESS_GAIN)
            self.events.append((EVENT_CLEANED, True))
            self._maybe_grow_up()
            return True
        if self._clean_cooldown > 0:
            self.events.append((EVENT_CLEAN_BLOCKED, None))
            return False
        self._clean_cooldown = config.CLEAN_COOLDOWN_SEC
        self.clean_meter = config.METER_MAX
        self._adjust_happiness(config.CLEAN_GENERAL_HAPPINESS_GAIN)
        self.events.append((EVENT_CLEANED, False))
        self._maybe_grow_up()
        return True

    def pet(self):
        if self.is_egg:
            return False
        if self._pet_cooldown > 0:
            self.events.append((EVENT_PET_BLOCKED, None))
            return False
        self._pet_cooldown = config.PET_COOLDOWN_SEC
        self._time_since_pet = 0.0
        self._adjust_happiness(config.PET_HAPPINESS_GAIN)
        self.events.append((EVENT_PET, None))
        self._maybe_grow_up()
        return True

    # ---- simulation tick -------------------------------------------------

    def update(self, dt):
        """Advance the simulation by dt seconds. Call every frame/tick."""
        if self._pet_cooldown > 0:
            self._pet_cooldown = max(0.0, self._pet_cooldown - dt)
        if self._clean_cooldown > 0:
            self._clean_cooldown = max(0.0, self._clean_cooldown - dt)

        if self.is_egg:
            self._hatch_timer -= dt
            if self._hatch_timer <= 0:
                self._hatch()
            return

        self._time_since_pet += dt

        self._poop_timer -= dt
        if self._poop_timer <= 0:
            self._poop_timer = _rand_range(self._rng, *config.POOP_INTERVAL_RANGE_SEC)
            if self.poop_count < config.MAX_POOP:
                self.poop_count += 1
                self.clean_meter = _clamp(
                    self.clean_meter - config.POOP_CLEAN_METER_HIT, config.METER_MIN, config.METER_MAX
                )
                self.events.append((EVENT_POOPED, None))

        self._hunger_timer -= dt
        if self._hunger_timer <= 0:
            self._hunger_timer = _rand_range(self._rng, *config.HUNGER_DECAY_INTERVAL_RANGE_SEC)
            self.hunger = _clamp(self.hunger - config.HUNGER_DECAY_AMOUNT, config.METER_MIN, config.METER_MAX)
            self.events.append((EVENT_HUNGRIER, None))

        neglected = (
            self.hunger < config.STARVING_THRESHOLD
            or self.poop_count > 0
            or self._time_since_pet > config.NEGLECT_PET_WINDOW_SEC
        )
        if neglected:
            self._sadness_timer -= dt
            if self._sadness_timer <= 0:
                self._sadness_timer = config.SADNESS_TICK_SEC
                self._adjust_happiness(-config.SADNESS_AMOUNT)
                self.events.append((EVENT_SAD, None))
        else:
            self._sadness_timer = config.SADNESS_TICK_SEC

    def drain_events(self):
        """Pop and return all events queued since the last call."""
        events = self.events
        self.events = []
        return events
