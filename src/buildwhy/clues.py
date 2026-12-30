"""Turn a raw build log into lines, and each line into yes-or-no clues about whether it says why the build failed."""

import re
from collections import Counter

COLOUR = re.compile(r"\x1b?\[[0-9;?]*[mKGHJ]|\x1b\([A-Z]")
RED = re.compile(r"\x1b\[(?:\d+;)*(?:31|91)(?:;\d+)*m")
I = re.I

SIGNS = {
    "error word": re.compile(r"\berrors?\b|err!", I),
    "fail word": re.compile(r"\bfail(?:s|ed|ing|ures?)?\b", I),
    "crash word": re.compile(r"traceback|\bpanic|\bfatal\b|\baborted\b|segfault|segmentation|core dumped|uncaught|unhandled", I),
    "shouting": re.compile(r"\b(?:FAIL(?:ED|URES?)?|ERRORS?|FATAL)\b"),
    "error with detail": re.compile(r"\berror(?:\[\w+\])?\]?:? \S|\berror:", I),
    "named exception": re.compile(r"\b\w+(?:Error|Exception|Failure)\b"),
    "nothing wrong": re.compile(r"\b(?:0|no) (?:errors?|failures?|failed|failing)\b|\b(?:errors?|failures?|failed)[:=] ?0\b", I),
    "warning": re.compile(r"\bwarn(?:ing)?s?\b|deprecat", I),
    "expectation": re.compile(r"\bexpected\b|\bactual\b|\bassert|but (?:got|was)\b|should (?:be|have|equal)", I),
    "something missing": re.compile(r"cannot|can't|not found|no such|undefined|unable to|unexpected|\bmissing\b|unknown|invalid|denied|timed? ?out|could(?: not|n't)|not in scope|refused", I),
    "file and line": re.compile(r"[\w)\]]\.\w+:\d+|\bline \d+|\.\w+\(\d+[,)]"),
    "stack frame": re.compile(r"^(?:at |from \S+:\d|File \"|#\d+ |\S+:\d+:in )"),
    "numbered": re.compile(r"^\d+\) \S"),
    "cross mark": re.compile(r"[✗✘✖❌●×]|^\[-\]|\*\*\* |^not ok\b"),
    "passing": re.compile(r"[✓✔✅]|^ok\b|\bPASS(?:ED)?\b|\bpassed\b|\bok$|^\[\+\]|up.to.date|succe(?:ss|eded)", I),
    "bad exit": re.compile(r"exit(?:ed)?(?: with)?(?: code| status)?:? [1-9]\d*\b|non-?zero|Error [1-9]\d*$", I),
    "command": re.compile(r"^(?:\$ |\+ \S|> \S)"),
    "fetching": re.compile(r"\b(?:download|fetch|install|unpack|select|collect|resolv|extract|prepar|clon|compil|build|copy|generat|creat)(?:ing|ed)\b|^get:|\d+%|https?://", I),
    "rule": re.compile(r"[=_─]{5,}|[-*~]{6,}"),
    "tally": re.compile(r"\b\d+ (?:tests?|failed|failing|failures?|errors?|passed|passing|examples|problems?|issues?)\b|\btests?(?: run)?:", I),
    "diff mark": re.compile(r"^[-+](?![-+])\s?\S"),
    "service": re.compile(r"^travis_|^##\[(?:end)?group|^Done\. Your build|^section_"),
}  # fmt: skip
SELF = [*SIGNS, "red text", "indented", "very short", "very long", "only once", "many times"]
NEARBY = ["error word", "crash word", "shouting", "error with detail", "named exception", "expectation", "something missing", "file and line", "stack frame",
          "numbered", "cross mark", "passing", "bad exit", "command", "fetching", "tally", "red text"]  # fmt: skip
SPANS = [("1-3 before", -3, -1), ("4-15 before", -15, -4), ("1-3 after", 1, 3), ("4-15 after", 4, 15)]
PLACE = ["first tenth", "last 30 lines", "last 100 lines", "up to 5 before the bad exit", "6-30 before the bad exit", "31-150 before the bad exit",
         "after the bad exit", "same command as the bad exit", "no bad exit seen"]  # fmt: skip
NAMES = SELF + [f"{n}, {s[0]}" for n in NEARBY for s in SPANS] + PLACE
# the line where the build service itself says that a command failed
GAVE_UP = re.compile(r"^(?:The command .* (?:exited with|failed and exited with) [1-9]\d*|##\[error\]Process completed with exit code [1-9]|ERROR: Job failed)")


def split(text):
    """The lines that hold any text, as (line number in the file, raw line). A redrawn progress bar counts as several lines."""
    out = []
    for n, row in enumerate(text.replace("\r\n", "\n").split("\n"), 1):
        for part in row.split("\r"):
            if COLOUR.sub("", part).strip():
                out.append((n, part))
    return out


def clean(raw):
    return " ".join(COLOUR.sub("", raw).split())


def find(raws):
    """For each clue, the positions of the lines that have it."""
    size = len(raws)
    lines = [clean(r) for r in raws]
    seen = Counter(lines)
    on = {name: [] for name in SELF}
    for i, (raw, line) in enumerate(zip(raws, lines)):
        part = line[:400]
        for name, sign in SIGNS.items():
            if sign.search(part):
                on[name].append(i)
        if RED.search(raw):
            on["red text"].append(i)
        if COLOUR.sub("", raw)[:2].isspace():
            on["indented"].append(i)
        if len(line) < 4:
            on["very short"].append(i)
        if len(line) > 300:
            on["very long"].append(i)
        if seen[line] == 1:
            on["only once"].append(i)
        elif seen[line] > 5:
            on["many times"].append(i)
    for name in NEARBY:
        for label, lo, hi in SPANS:
            hits = set()
            for i in on[name]:  # line j sees the sign when lo <= i - j <= hi
                hits.update(range(max(0, i - hi), min(size, i - lo + 1)))
            on[f"{name}, {label}"] = list(hits)
    on["first tenth"] = list(range(size // 10))
    on["last 30 lines"] = list(range(max(0, size - 30), size))
    on["last 100 lines"] = list(range(max(0, size - 100), size))
    stops = [i for i, line in enumerate(lines) if GAVE_UP.search(line)]
    at = stops[0] if stops else None
    for name in PLACE[3:]:
        on[name] = []
    if at is None:
        on["no bad exit seen"] = list(range(size))
    else:
        on["up to 5 before the bad exit"] = list(range(max(0, at - 5), at + 1))
        on["6-30 before the bad exit"] = list(range(max(0, at - 30), max(0, at - 5)))
        on["31-150 before the bad exit"] = list(range(max(0, at - 150), max(0, at - 30)))
        on["after the bad exit"] = list(range(at + 1, size))
        start = max((i for i in on["command"] if i < at and lines[i].startswith("$ ")), default=0)
        on["same command as the bad exit"] = list(range(start, at + 1))
    return lines, on
