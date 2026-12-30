"""The demo page: recorded LogChunks results, and four made-up logs read live."""

import json
import random
from pathlib import Path

from . import pick
from .clues import COLOUR

DATA = Path(__file__).parent / "data"
RED, OFF = "\x1b[31m", "\x1b[0m"


def fetch(rng, n):
    names = ["maple", "copper", "harbor", "lantern", "pebble", "willow", "saddle", "ribbon", "anchor", "thistle"]
    return [f"Downloading {rng.choice(names)}-{rng.choice(names)}-{rng.randint(0, 9)}.{rng.randint(0, 20)}.tar.gz ({rng.randint(9, 900)} kB)" for _ in range(n)]


def python_tests(rng):
    head = ["$ pip install -r requirements.txt", *fetch(rng, 160), "Successfully installed 48 packages", "$ pytest -v"]
    head += [f"tests/test_{rng.choice(['cart', 'stock', 'mail', 'login'])}.py::test_case_{i} PASSED [{i * 100 // 520}%]" for i in range(520)]
    why = ["_____________ test_total_with_two_coupons _____________", "    def test_total_with_two_coupons():", "        cart = Cart([Item('kettle', 40)])",
           f"{RED}>       assert cart.total(['TEN', 'FIVE']) == 34{OFF}", f"{RED}E       assert 34.2 == 34{OFF}", "tests/test_cart.py:88: AssertionError"]  # fmt: skip
    tail = ["=========== 1 failed, 520 passed in 41.20s ===========", 'The command "pytest -v" exited with 1.', "$ ./ci/upload-logs.sh"]
    tail += [f"uploading artifact {i}: error report retry, connection failed" for i in range(70)] + ["Done. Your build exited with 1."]
    return head, why, tail


def node_build(rng):
    head = ["$ npm ci", *[f"npm WARN deprecated {rng.choice(['left', 'tiny', 'fast'])}-{rng.randint(1, 99)}@1.{i}.0: no longer supported" for i in range(140)],
            "added 1311 packages in 32s", "$ npm run build", "> teapot-shop@2.1.0 build", "> bundle src/index.ts"]  # fmt: skip
    head += [f"  built src/pages/page{i}.ts in {rng.randint(3, 90)}ms" for i in range(260)]
    why = ["src/pages/checkout.ts:41:17 - error TS2345: Argument of type 'string' is not assignable to parameter of type 'Money'.",
           "41   addShipping(order, form.shipping);", f"{RED}                        ~~~~~~~~~~~~~{OFF}", "Found 1 error in src/pages/checkout.ts:41"]  # fmt: skip
    tail = ["npm ERR! code ELIFECYCLE", "npm ERR! errno 2", "npm ERR! teapot-shop@2.1.0 build: `bundle src/index.ts`", "npm ERR! Exit status 2",
            "npm ERR! A complete log of this run can be found in: /tmp/npm/debug.log", 'The command "npm run build" exited with 2.', "Done. Your build exited with 1."]  # fmt: skip
    return head, why, tail


def java_tests(rng):
    head = ["$ ./gradlew test", *fetch(rng, 210), "> Task :compileJava", "> Task :test"]
    for i in range(300):
        head.append(f"shop.{rng.choice(['Stock', 'Refund', 'Search'])}Test > case{i} PASSED")
        if i % 25 == 0:
            head += ["WARN  Pool - connection failed, trying again (this is part of the test)", "java.io.IOException: made on purpose by RetryTest", f"\tat shop.net.Pool.open(Pool.java:{40 + i})"]  # fmt: skip
    why = ["shop.RefundTest > refundsOnlyOnce FAILED", "    java.lang.IllegalStateException: refund 7731 was already paid", "        at shop.Refund.pay(Refund.java:52)", "        at shop.RefundTest.refundsOnlyOnce(RefundTest.java:31)"]  # fmt: skip
    tail = [f"shop.ZoneTest > zone{i} PASSED" for i in range(90)]
    tail += ["301 tests completed, 1 failed", "> Task :test FAILED", "FAILURE: Build failed with an exception.", "* What went wrong:", "Execution failed for task ':test'.",
             "> There were failing tests. See the report at: build/reports/tests/test/index.html", "* Try:", "Run with --stacktrace option to get the stack trace.",
             "BUILD FAILED in 2m 9s", 'The command "./gradlew test" exited with 1.', "Done. Your build exited with 1."]  # fmt: skip
    return head, why, tail


def quiet_reason(rng):
    """A hard one: the reason is a plain sentence far from the end, with no word that sounds like trouble."""
    head = ["$ ./scripts/release-check.sh", *[f"checking page {i} of the handbook" for i in range(330)]]
    why = ["page 331 is 14 words longer than the limit of 800"]
    tail = [f"checking page {i} of the handbook" for i in range(332, 700)]
    tail += ["ERROR: sample message printed by the self-test, ignore", "all pages read", 'The command "./scripts/release-check.sh" exited with 1.', "Done. Your build exited with 1."]
    return head, why, tail


CASES = {"A Python test": python_tests, "A web shop build": node_build, "A Java test": java_tests, "A quiet reason": quiet_reason}


def invented():
    """(name, log text, positions of the lines that say why). All made up."""
    out = []
    for k, (name, make) in enumerate(CASES.items()):
        head, why, tail = make(random.Random(k))
        out.append((name, "\n".join(head + why + tail) + "\n", list(range(len(head), len(head) + len(why)))))
    return out


def read_all():
    model, cases = pick.load(), []
    for name, text, reason in invented():
        rows, lines, shown, chance, on = pick.why(text, pick.LINES, model)
        ways = {"buildwhy": shown, "around last error": pick.around(lines, pick.LINES), "last lines": pick.last_lines(lines, pick.LINES), "before the bad exit": pick.before_exit(lines, pick.LINES)}
        cases.append({
            "name": name, "size": len(rows), "reason": reason,
            "ways": {w: {"shown": s, "found": len(set(s) & set(reason)), "text": [COLOUR.sub("", rows[i][1])[:160] for i in s]} for w, s in ways.items()},
            "clues": {i: pick.reasons(model, on, i) for i in shown},
        })  # fmt: skip
    return cases


def run(out):
    results, cases = json.loads((DATA / "results.json").read_text()), read_all()
    blob = json.dumps({"results": results, "cases": cases}, separators=(",", ":"), ensure_ascii=False).replace("<", "\\u003c")
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text((DATA / "page.html").read_text().replace("/*DATA*/null", blob))
    f = results["final"]
    at = f["budgets"].index(pick.LINES)
    say = [f"Recorded test on {f['logs']} real failed builds from {f['projects']} projects set aside (not run again here).",
           f"Share of logs where {pick.LINES} lines show the reason:"]  # fmt: skip
    say += [f"  {name:<22}{found[at]:>7.1%}" for name, found in f["found"].items()]
    say += ["", "Read just now, made-up logs. Lines of the reason shown:"]
    for c in cases:
        say.append(f"  {c['name']:<20}{c['size']:>6,} lines   " + "   ".join(f"{w}: {v['found']} of {len(c['reason'])}" for w, v in c["ways"].items()))
    return "\n".join([*say, "", f"Wrote {out}"])
