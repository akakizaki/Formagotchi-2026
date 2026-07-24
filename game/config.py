# Tunable game balance.
#
# These numbers are a first pass aimed at a ~10 minute full life cycle
# (egg -> Form 1 -> Form 2 -> Form 3 -> Form 4 -> shipped), assuming a
# player who checks in and does a feed/clean/pet pass every ~15-20s.
# They are placeholders -- playtest on real hardware and adjust freely,
# nothing else in the codebase depends on the exact values.

STAGE_NAMES = ["Form 1", "Form 2", "Form 3", "Form 4"]
NUM_GROWTH_STAGES = len(STAGE_NAMES)

# Happiness needed to grow out of each stage (index 0 == Form 1, etc).
HAPPINESS_THRESHOLDS = [60, 75, 90, 100]

HATCH_TIME_SEC = 8.0  # egg -> Form 1

METER_MIN = 0
METER_MAX = 100

# Feeding (resin).
FEED_HUNGER_GAIN = 35
FEED_HAPPINESS_GAIN = 6
FOOD_SPRITES = ["droplet_a", "droplet_b", "droplet_c"]  # cosmetic only

# Cleaning. Cleaning up an actual poop (resin spill) always works and is the
# bigger happiness bump; "just tidying" when there's no mess is smaller and
# rate-limited so it can't be spammed for free happiness.
CLEAN_POOP_HAPPINESS_GAIN = 8
CLEAN_GENERAL_HAPPINESS_GAIN = 3
CLEAN_COOLDOWN_SEC = 1.5

# Petting.
PET_HAPPINESS_GAIN = 4
PET_COOLDOWN_SEC = 1.5

# Poop (resin spills).
MAX_POOP = 3
POOP_INTERVAL_RANGE_SEC = (18.0, 32.0)
POOP_CLEAN_METER_HIT = 34  # how much each poop drops the clean meter

# Hunger drifts down (Tama gets hungrier) on a random timer.
HUNGER_DECAY_INTERVAL_RANGE_SEC = (14.0, 24.0)
HUNGER_DECAY_AMOUNT = 18

# Neglect -> sadness. If any of these conditions hold, happiness slowly
# drains every SADNESS_TICK_SEC.
STARVING_THRESHOLD = 20  # hunger meter below this counts as "hungry"
NEGLECT_PET_WINDOW_SEC = 25.0  # no pet in this long counts as "lonely"
SADNESS_TICK_SEC = 4.0
SADNESS_AMOUNT = 2
