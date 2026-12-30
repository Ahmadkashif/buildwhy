"""Fit the clue weights and measure them on LogChunks. Needs numpy (a development dependency)."""

import json
import multiprocessing as mp
import random
import zlib
from collections import defaultdict
from pathlib import Path

import numpy as np

from . import pick
from .clues import NAMES, find, split
from .logchunks import examples, is_aside, locate

BUDGETS = (10, 20, 30, 50)
FOLDS = 5


def _read(job):
    n, (project, text, marked) = job
    lines, on = find([raw for _, raw in split(text)])
    x = np.zeros((len(lines), len(NAMES)), dtype=bool)
    for k, name in enumerate(NAMES):
        x[on[name], k] = True
    places = locate(lines, marked)
    base = {}
    for b in BUDGETS:
        base["last lines", b] = pick.last_lines(lines, b)
        base["around last error", b] = pick.around(lines, b)
        base["before the bad exit", b] = pick.before_exit(lines, b)
    first = lines[places[0][0]] if places else ""
    return {"n": n, "project": project, "size": len(lines), "x": np.packbits(x, axis=1), "places": places, "base": base,
            "want": sum(1 for _ in split(marked)), "first": first}  # fmt: skip


def read(root, jobs=4):
    with mp.get_context("spawn").Pool(jobs) as pool:
        logs = list(pool.imap(_read, enumerate(examples(root)), chunksize=8))
    return logs


def table(log):
    return np.unpackbits(log["x"], axis=1, count=len(NAMES)).astype(np.float32)


def sample(log, rng):
    """Marked lines and some of the others, weighed so that marked and unmarked count the same and each log counts once."""
    yes = sorted({i for p in log["places"] for i in p})
    mark = set(yes)
    near = {i for y in yes for i in range(max(0, y - 40), min(log["size"], y + 41))} - mark
    near = rng.sample(sorted(near), min(60, len(near)))
    far = [i for i in rng.sample(range(log["size"]), min(200, log["size"])) if i not in mark and i not in set(near)]
    if len(yes) > 60:
        yes = rng.sample(yes, 60)
    rows = yes + near + far
    y = np.r_[np.ones(len(yes)), np.zeros(len(near) + len(far))]
    w = np.r_[np.full(len(yes), 1 / len(yes)), np.full(len(near), 0.5 / max(1, len(near))), np.full(len(far), 0.5 / max(1, len(far)))]
    return table(log)[rows], y, w


def fit(logs, ridge=0.02, seed=1):
    """Logistic regression by Newton steps. Every project counts the same."""
    rng = random.Random(seed)
    logs = [g for g in logs if g["places"]]
    per = defaultdict(int)
    for g in logs:
        per[g["project"]] += 1
    parts = [(x, y, w / per[g["project"]]) for g in logs for x, y, w in [sample(g, rng)]]
    x = np.concatenate([p[0] for p in parts]).astype(np.float64)
    y, w = (np.concatenate([p[k] for p in parts]) for k in (1, 2))
    x = np.c_[np.ones(len(x)), x]
    w = w / w.sum()
    pull = np.r_[0, np.full(x.shape[1] - 1, ridge)]
    b = np.zeros(x.shape[1])
    for _ in range(30):
        p = 1 / (1 + np.exp(-(x @ b)))
        step = np.linalg.solve((x * (w * p * (1 - p))[:, None]).T @ x + np.diag(pull) + 1e-9 * np.eye(len(b)), x.T @ (w * (p - y)) + pull * b)
        b -= step
        if np.abs(step).max() < 1e-6:
            break
    return b


def chance(b, log):
    return (1 / (1 + np.exp(-(b[0] + table(log) @ b[1:].astype(np.float32))))).tolist()


def share(log, shown):
    """The share of the marked lines that is shown, at the place that is covered best. A lost line counts as not shown."""
    shown = set(shown)
    return max(len(shown.intersection(p)) for p in log["places"]) / log["want"]


def folds(projects):
    order = sorted(projects, key=lambda p: zlib.crc32(p.encode()))
    return {p: i % FOLDS for i, p in enumerate(order)}


def even(logs, values):
    """Average inside each project, then over projects."""
    by = defaultdict(list)
    for g, v in zip(logs, values):
        by[g["project"]].append(v)
    return {p: sum(v) / len(v) for p, v in by.items()}


def mean(d):
    d = list(d.values()) if isinstance(d, dict) else d
    return sum(d) / len(d)


def dump(path, data):
    Path(path).write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n")


METHODS = {"buildwhy": None, "around last error": "around last error", "last lines": "last lines", "before the bad exit": "before the bad exit"}


def gap(ours, theirs, seed=3, rounds=4000):
    """A 95% interval for the lead, by drawing whole projects again and again."""
    rng, names = random.Random(seed), sorted(ours)
    diffs = [ours[p] - theirs[p] for p in names]
    draws = sorted(sum(rng.choices(diffs, k=len(diffs))) / len(diffs) for _ in range(rounds))
    return [mean(diffs), draws[int(0.025 * rounds)], draws[int(0.975 * rounds)]]


def score(logs, chances, count):
    """Every method, at every budget, on the same logs."""
    out = {"projects": len({g["project"] for g in logs}), "logs": len(logs), "budgets": list(BUDGETS), "found": {}, "share": {}, "read": [], "read_or_all": {}, "lead": {}}
    out["median_log"] = sorted(g["size"] for g in logs)[len(logs) // 2]
    out["median_mark"] = sorted(g["want"] for g in logs)[len(logs) // 2]
    out["possible"] = [mean(even(logs, [2 * b >= g["want"] for g in logs])) for b in BUDGETS]
    kept = {}
    for name, key in METHODS.items():
        for table_ in ("found", "share", "read_or_all"):
            out[table_][name] = []
        for b in BUDGETS:
            s = [share(g, pick.blocks(c, b, count) if key is None else g["base"][key, b]) for g, c in zip(logs, chances)]
            kept[name, b] = even(logs, [v >= 0.5 for v in s])
            out["found"][name].append(mean(kept[name, b]))
            out["share"][name].append(mean(even(logs, s)))
            out["read_or_all"][name].append(mean(even(logs, [min(1, b / g["size"]) if v >= 0.5 else 1 for g, v in zip(logs, s)])))
    out["read"] = [mean(even(logs, [min(1, b / g["size"]) for g in logs])) for b in BUDGETS]
    for name in list(METHODS)[1:]:
        out["lead"][name] = gap(kept["buildwhy", 30], kept[name, 30])
    out["by_project"] = {p: [kept[m, 30][p] for m in METHODS] for p in sorted(kept["buildwhy", 30])}
    return out


def alike(line):
    """A marked line without its numbers and paths, to spot the same failure in another project."""
    return "".join(ch for ch in " ".join(w for w in line.split() if "/" not in w) if ch.isalpha()).lower()


def crossval(logs, ridge):
    fold = folds({g["project"] for g in logs})
    fits = [fit([g for g in logs if fold[g["project"]] != f], ridge) for f in range(FOLDS)]
    return [chance(fits[fold[g["project"]]], g) for g in logs]


def run(root, ridge=0.005, count=3, final=False):
    logs = read(root)
    aside = is_aside({g["project"] for g in logs})
    lost = sum(not g["places"] for g in logs)
    dev = [g for g in logs if g["project"] not in aside and g["places"]]
    out = {"lost": lost, "aside": sorted(aside), "cross_validated": score(dev, crossval(dev, ridge), count)}
    b = fit(dev, ridge)
    model = {"start": round(float(b[0]), 3), "weights": {n: round(float(w), 3) for n, w in zip(NAMES, b[1:])}, "blocks": count}
    if final:
        b = np.array([model["start"], *model["weights"].values()])
        end = [g for g in logs if g["project"] in aside and g["places"]]
        ch = [chance(b, g) for g in end]
        out["final"] = score(end, ch, count)
        known = {alike(g["first"]) for g in dev}
        new = [(g, c) for g, c in zip(end, ch) if alike(g["first"]) not in known]
        out["final_new_failures"] = score([g for g, _ in new], [c for _, c in new], count)
    return model, out
