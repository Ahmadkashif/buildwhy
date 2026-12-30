"""Choose which lines of a failed build log to show."""

import json
import math
import re
from pathlib import Path

from .clues import GAVE_UP, NAMES, PLACE, find, split

MODEL = Path(__file__).parent / "data" / "model.json"
LINES = 30
SAID_SO = re.compile(r"error|fail", re.I)


def load():
    return json.loads(MODEL.read_text())


def chances(model, on, size):
    """How likely each line is to be part of the reason, from 0 to 1. A sum of clue weights through a logistic curve."""
    total = [model["start"]] * size
    for name, weight in model["weights"].items():
        for i in on[name]:
            total[i] += weight
    return [1 / (1 + math.exp(-max(-30.0, min(30.0, t)))) for t in total]


def blocks(chance, budget, count):
    """The best `count` blocks of neighbouring lines, budget / count lines each. Never more than `budget` lines in all."""
    size = len(chance)
    if size <= budget:
        return list(range(size))
    shown, left = set(), list(chance)
    for b in range(count):
        width = budget // count + (b < budget % count)
        run = sum(left[:width])
        best, at = run, 0
        for i in range(width, size):
            run += left[i] - left[i - width]
            if run > best + 1e-12:
                best, at = run, i - width + 1
        for i in range(at, at + width):
            shown.add(i)
            left[i] = 0.0
    # blocks may overlap: spend what is left on the best line next to a shown one
    while len(shown) < budget:
        edge = {j for i in shown for j in (i - 1, i + 1) if 0 <= j < size and j not in shown}
        shown.add(max(edge, key=lambda j: (chance[j], -j)))
    return sorted(shown)


def last_lines(lines, budget):
    return list(range(max(0, len(lines) - budget), len(lines)))


def around(lines, budget, before=5 / 6, sign=SAID_SO):
    """A block around the last line that says error or fail. Five in six lines go before it."""
    at = next((i for i in range(len(lines) - 1, -1, -1) if sign.search(lines[i])), len(lines) - 1)
    start = max(0, min(at - round((budget - 1) * before), len(lines) - budget))
    return list(range(start, min(len(lines), start + budget)))


def before_exit(lines, budget):
    """The block that ends where the build service first says that a command failed, or at the end of the log."""
    stop = next((i for i, line in enumerate(lines) if GAVE_UP.search(line)), len(lines) - 1)
    return list(range(max(0, stop - budget + 1), stop + 1))


def why(text, budget=LINES, model=None):
    """Read a log. Returns (rows, shown positions, chance of each line, clues). A row is (line number in the file, raw line)."""
    model = model or load()
    rows = split(text)
    lines, on = find([raw for _, raw in rows])
    chance = chances(model, on, len(rows))
    return rows, lines, blocks(chance, budget, model["blocks"]) if rows else [], chance, on


def reasons(model, on, i, top=3):
    """The clues that spoke loudest for line i."""
    got = [(model["weights"][n], n) for n in NAMES if model["weights"].get(n, 0) > 0.15 and i in on[n]]
    return [n.replace(",", "") + (" it" if n[-5:] in ("after", "efore") and n not in PLACE else "") for _, n in sorted(got, reverse=True)[:top]]
