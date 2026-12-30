import argparse
import sys
from pathlib import Path

from . import pick
from .clues import COLOUR

QUIET = 0.5  # below this, no line in the log looks like a reason


def tidy(raw, width=200):
    """A raw log line made safe for a terminal: no colours, no control characters, not too long."""
    line = "".join(ch for ch in COLOUR.sub("", raw).replace("\t", "    ") if ch.isprintable()).rstrip()
    return line if len(line) <= width else line[: width - 3] + "..."


def excerpt(rows, shown, chance, on=None, model=None):
    """The shown lines with their line numbers, a gap mark between blocks, and on request the clues behind the best line of each block."""
    out, block = [], []

    def close():
        if on is not None and block:
            top = max(block, key=lambda i: chance[i])
            out.append(f"{'':>8}   ^ line {rows[top][0]} stood out: {', '.join(pick.reasons(model, on, top)) or 'no single clue'}")

    for k, i in enumerate(shown):
        if k and i != shown[k - 1] + 1:
            close()
            out.append(f"{'...':>8}")
            block = []
        block.append(i)
        out.append(f"{rows[i][0]:>8}   {tidy(rows[i][1])}")
    close()
    return out


def show(args):
    if args.log == "-":
        text = sys.stdin.buffer.read().decode(errors="replace")
    else:
        text = Path(args.log).read_text(errors="replace")
    model = pick.load()
    rows, _, shown, chance, on = pick.why(text, args.lines, model)
    if not rows:
        sys.exit("The log is empty.")
    print(f"{len(shown)} of {len(rows):,} lines ({len(shown) / len(rows):.1%})")
    if max(chance) < QUIET:
        print("No line looks much like a reason. These are the least unlikely ones, so read the log itself.")
    print("\n".join(excerpt(rows, shown, chance, on if args.why else None, model)))


def bench(args):
    try:
        from .bench import dump, run
    except ImportError:
        sys.exit("bench needs numpy: run it with `uv run` from a checkout.")
    if not (Path(args.folder) / "build-failure-reason").is_dir():
        sys.exit(f"{args.folder} is not an unpacked LogChunks folder.")
    model, results = run(args.folder, final=args.final)
    parts = {"cross_validated": "Projects used for fitting, each scored by weights fitted without it", "final": "Projects set aside",
             "final_new_failures": "Set aside, without failures also seen in fitting"}  # fmt: skip
    for key, title in parts.items():
        if key in results:
            r = results[key]
            print(f"\n{title}: {r['logs']} logs, {r['projects']} projects. Share of logs with the reason shown:")
            print(f"{'lines shown':<22}" + "".join(f"{b:>8}" for b in r["budgets"]))
            for name, found in r["found"].items():
                print(f"{name:<22}" + "".join(f"{v:>8.1%}" for v in found))
    if args.save:
        folder = Path(args.save)
        folder.mkdir(parents=True, exist_ok=True)
        dump(folder / "model.json", model)
        dump(folder / "results.json", results)


def demo(args):
    from .demo import run

    print(run(args.out))


def lines(value):
    n = int(value)
    if n < 1:
        raise argparse.ArgumentTypeError("must be 1 or more")
    return n


def main(argv=None):
    p = argparse.ArgumentParser(prog="buildwhy", description="Show the few lines of a failed build log that say why it failed.")
    sub = p.add_subparsers(required=True)
    s = sub.add_parser("show", help="show the lines that matter in one log")
    s.add_argument("log", help="a log file, or - to read from a pipe")
    s.add_argument("--lines", type=lines, default=pick.LINES, help="how many lines to show at most (default 30)")
    s.add_argument("--why", action="store_true", help="name the clues behind each block")
    s.set_defaults(run=show)
    s = sub.add_parser("bench", help="repeat the test on LogChunks")
    s.add_argument("folder", help="the unpacked LogChunks folder")
    s.add_argument("--final", action="store_true", help="also score the projects set aside")
    s.add_argument("--save", help="folder for model.json and results.json")
    s.set_defaults(run=bench)
    s = sub.add_parser("demo", help="write the demo page")
    s.add_argument("--out", default="demo/index.html")
    s.set_defaults(run=demo)
    args = p.parse_args(argv)
    try:
        args.run(args)
    except OSError as e:
        sys.exit(f"Can't read or write {e.filename}: {e.strerror}")
