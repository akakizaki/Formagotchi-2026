# Random "Adjective Animal" name generator, lightly Formlabs-flavored.
# Kept as plain lists + randint (not random.choice) since not every
# MicroPython build ships choice() on the random module.

ADJECTIVES = [
    "Glossy", "Resinous", "Speedy", "Precise", "Sturdy", "Translucent",
    "Cured", "Matte", "Layered", "Smooth", "Rigid", "Flexible", "Tough",
    "Crystal", "Amber", "Frosty", "Polished", "Sleek", "Vivid", "Grippy",
]

ANIMALS = [
    "Otter", "Falcon", "Panda", "Newt", "Yak", "Gecko", "Heron", "Vole",
    "Lynx", "Ibis", "Marmot", "Tapir", "Quokka", "Ferret", "Wombat", "Loon",
]


def _pick(rng, seq):
    return seq[rng.randint(0, len(seq) - 1)]


def generate_name(rng):
    return "%s %s" % (_pick(rng, ADJECTIVES), _pick(rng, ANIMALS))
