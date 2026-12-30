"""Read LogChunks: real failed build logs with the explaining lines marked by hand."""

import hashlib
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

from .clues import clean, split

ASIDE = 20  # projects kept for one final score


def is_aside(projects):
    """The projects set aside, chosen by a hash of their name, so nobody picks them."""
    return set(sorted(projects, key=lambda p: hashlib.sha256(f"buildwhy {p}".encode()).hexdigest())[:ASIDE])


def examples(root):
    """Yields (project, log text, marked text) in a fixed order."""
    root = Path(root)
    for f in sorted((root / "build-failure-reason").glob("*/*.xml")):
        for e in ET.parse(f).getroot().iter("Example"):
            path = e.findtext("Log")
            yield path.split("/")[1], (root / "logs" / path).read_text(errors="replace"), e.findtext("Chunk") or ""


def locate(lines, marked):
    """Where the marked lines sit in the log: a list of places, each a list of positions. Usually one place.

    The marks are text, not line numbers, so the text has to be found again. A place is kept when it holds at least
    half of the marked lines in order, and nearly as many as the best place."""
    want = [w for w in (clean(raw) for _, raw in split(marked)) if w]
    if not want:
        return []
    where = {}
    for i, line in enumerate(lines):
        where.setdefault(line, []).append(i)
    # the mark may start or stop in the middle of a line
    ends = {}
    for k in {0, len(want) - 1}:
        w = want[k]
        if w not in where and len(w) >= 4:
            ends[k] = [i for i, line in enumerate(lines) if (line.endswith(w) if k == 0 else line.startswith(w)) or (len(want) == 1 and w in line)]
    votes = Counter()
    for k, w in enumerate(want):
        spots = ends.get(k) or where.get(w, [])
        if len(spots) <= 300:
            votes.update(i - k for i in spots)
    places = []
    for start, _ in votes.most_common(40):
        got, last, shift = [], -1, start  # shift grows when the log has lines that the mark left out
        for k, w in enumerate(want):
            near = range(max(last + 1, k + shift - 3), min(len(lines), k + shift + 30))
            spots = set(ends.get(k, ()))
            hits = [i for i in near if lines[i] == w or i in spots]
            if hits:
                last = min(hits, key=lambda i: abs(i - k - shift))
                shift = last - k
                got.append(last)
        places.append(got)
    best = max(map(len, places), default=0)
    if best * 2 < len(want):
        return []
    keep = []
    for got in sorted(places, key=len, reverse=True):
        if len(got) >= 0.9 * best and not any(set(got) & set(k) for k in keep):
            keep.append(got)
    return sorted(keep)
