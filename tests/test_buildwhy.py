import json
import os
import random
import re

import pytest

from buildwhy import cli, pick
from buildwhy.clues import clean, find, split
from buildwhy.demo import DATA, invented
from buildwhy.logchunks import ASIDE, is_aside, locate

# every log in these tests is made up


@pytest.fixture
def results():
    return json.loads((DATA / "results.json").read_text())


def noisy(reason, before=400, after=200):
    head = ["$ make test", *[f"ok {i} - case {i}" for i in range(before)]]
    tail = ['The command "make test" exited with 1.', "$ ./upload.sh", *[f"upload {i}: error, connection failed, retry" for i in range(after)]]
    return "\n".join(head + reason + tail)


REASON = ["test_price (tests.test_shop.PriceTest) FAILED", "    AssertionError: expected 12 but got 13", "    at tests/test_shop.py:40"]


@pytest.mark.parametrize("budget", [1, 2, 7, 30, 1000])
def test_never_shows_more_than_asked(budget):
    rows, _, shown, _, _ = pick.why(noisy(REASON), budget)
    assert len(shown) == min(budget, len(rows))
    assert shown == sorted(set(shown)) and shown[-1] < len(rows)


def test_blocks_spend_the_whole_budget_on_any_scores():
    rng = random.Random(4)
    for _ in range(200):
        chance = [rng.choice([0, 0, 0.2, 0.9, 1]) for _ in range(rng.randint(1, 60))]
        budget, count = rng.randint(1, 40), rng.randint(1, 5)
        assert len(pick.blocks(chance, budget, count)) == min(budget, len(chance))


def test_finds_a_reason_buried_under_later_errors():
    rows, lines, shown, _, _ = pick.why(noisy(REASON))
    text = [rows[i][1] for i in shown]
    assert all(r in text for r in REASON)
    for rule in (pick.around, pick.last_lines):
        assert not any(rows[i][1] in REASON for i in rule(lines, 30))


def test_line_numbers_match_the_file():
    text = "one\n\n\x1b[31m\x1b[0m\r\nfour 10%\rfour 100%\nfive"
    assert split(text) == [(1, "one"), (4, "four 10%"), (4, "four 100%"), (5, "five")]


def test_around_uses_the_last_error_and_keeps_its_size():
    lines = ["x"] * 50 + ["error: a"] + ["x"] * 100 + ["it FAILED"] + ["x"] * 100
    got = pick.around(lines, 30)
    assert len(got) == 30 and 151 in got and 50 not in got
    for at in (0, 49):  # at either edge of the log it still gets all its lines
        lines = ["x"] * 50
        lines[at] = "error"
        assert len(pick.around(lines, 30)) == 30 and at in pick.around(lines, 30)


def test_before_exit_stops_at_the_first_failed_command():
    lines = ["x"] * 60 + ['The command "a" exited with 0.', 'The command "b" exited with 2.', "x", 'The command "c" exited with 1.']
    assert pick.before_exit(lines, 30) == list(range(32, 62))


def test_nearby_clues_reach_only_as_far_as_they_say():
    on = find(["x"] * 20 + ["Traceback"] + ["x"] * 20)[1]
    assert sorted(on["crash word, 1-3 before"]) == [21, 22, 23]
    assert sorted(on["crash word, 1-3 after"]) == [17, 18, 19]
    assert sorted(on["crash word, 4-15 before"]) == list(range(24, 36))


def test_marks_are_found_by_place_and_not_by_loose_text():
    lines = ["}", "Error:", "x"] * 5 + ["Error:", "boom at line 3", "}"] + ["}", "x"] * 5
    assert locate(lines, "Error:\n  boom at line 3\n}") == [[15, 16, 17]]
    assert locate(lines, "nothing like this\nor this") == []


def test_a_mark_that_starts_inside_a_line_is_found():
    lines = ["start", "[error] shop.scala:3: not a member", "[error] one error found"]
    assert locate(lines, "error] shop.scala:3: not a member\n[error] one error found") == [[1, 2]]


def test_a_repeated_mark_counts_at_each_place():
    lines = ["a", "bad thing", "worse thing", "b", "bad thing", "worse thing"]
    assert locate(lines, "bad thing\nworse thing") == [[1, 2], [4, 5]]


def test_the_split_is_by_project_and_ignores_order(results):
    names = [f"p{i}" for i in range(80)]
    assert is_aside(names) == is_aside(names[::-1]) and len(is_aside(names)) == ASIDE
    assert not set(results["cross_validated"]["by_project"]) & set(results["final"]["by_project"])
    assert set(results["final"]["by_project"]) == set(results["aside"])


def test_fitting_learns_from_marks_and_leaves_the_tested_project_out(monkeypatch):
    np = pytest.importorskip("numpy")
    from buildwhy import bench

    seen = []
    monkeypatch.setattr(bench, "fit", lambda logs, ridge: seen.append({g["project"] for g in logs}) or np.zeros(1))
    monkeypatch.setattr(bench, "chance", lambda b, g: next(i for i, s in enumerate(seen) if s is not None and g["project"] not in s))
    logs = [{"project": f"p{i % 12}"} for i in range(40)]
    fold = bench.folds({g["project"] for g in logs})
    assert bench.crossval(logs, 1) == [fold[g["project"]] for g in logs]


def test_score_gives_no_credit_for_marks_that_were_lost():
    pytest.importorskip("numpy")
    from buildwhy.bench import share

    log = {"places": [[3, 4], [10, 11]], "want": 4}
    assert share(log, [3, 4]) == 0.5
    assert share(log, [3, 11]) == 0.25  # two halves from different places don't add up


def test_show_command(tmp_path, capsys):
    f = tmp_path / "log.txt"
    f.write_text(noisy(["\x1b[31mAssertionError: expected 1 but got 2\x1b[0m \x1b]0;evil\x07"]))
    cli.main(["show", str(f), "--lines", "12", "--why"])
    out = capsys.readouterr().out
    assert out.startswith("12 of 604 lines") and "expected 1 but got 2" in out and "stood out:" in out
    assert not re.search(r"[\x00-\x09\x0b-\x1f]", out)
    f.write_text("\n\n")
    with pytest.raises(SystemExit, match="empty"):
        cli.main(["show", str(f)])
    with pytest.raises(SystemExit, match="Can't read"):
        cli.main(["show", str(tmp_path / "none.txt")])


def test_says_so_when_nothing_stands_out(tmp_path, capsys):
    f = tmp_path / "log.txt"
    f.write_text("\n".join(["$ make", *[f"copying file {i}, ok" for i in range(200)], 'The command "make" exited with 0.', *["travis_time: x"] * 40]))
    cli.main(["show", str(f)])
    assert "No line looks much like a reason" in capsys.readouterr().out


def test_demo_is_self_contained_and_labelled(tmp_path, capsys):
    out = tmp_path / "x" / "index.html"
    cli.main(["demo", "--out", str(out)])
    page = out.read_text()
    assert "/*DATA*/null" not in page and "Made-up logs" in page and "Recorded results on real logs" in page
    assert not re.search(r'(?:src|href)="https?://[^"]*\.(?:js|css|woff2?)|@import|fetch\(', page)
    assert "0 of 1" in capsys.readouterr().out  # the hard log that every method misses stays in


def test_made_up_reasons_sit_where_the_demo_says():
    for _, text, reason in invented():
        rows = split(text)
        assert 0 < reason[0] and reason[-1] < len(rows)
        assert clean(rows[reason[-1] + 1][1]) != clean(rows[reason[-1]][1])


def test_claims_match_the_results(results):
    readme = (DATA.parents[2] / "README.md").read_text()
    f = results["final"]
    at = f["budgets"].index(30)
    for name, found in f["found"].items():
        row = next(r for r in readme.splitlines() if r.lower().replace("*", "").startswith(f"| {name}"))
        assert [c.strip(" *") for c in row.strip("|").split("|")[1:]] == [f"{v:.1%}" for v in found]
    assert f["lead"]["around last error"][1] > 0 and f["lead"]["last lines"][1] > 0
    low, high = f["lead"]["before the bad exit"][1:]
    assert low < 0 < high and f"{low * 100:.1f} and +{high * 100:.1f}" in readme
    for name in f["found"]:
        assert f"{f['read_or_all'][name][at]:.1%}" in readme


@pytest.mark.skipif("LOGCHUNKS" not in os.environ, reason="set LOGCHUNKS to the unpacked LogChunks folder")
def test_published_results_repeat(results):
    from buildwhy.bench import run

    model, again = run(os.environ["LOGCHUNKS"], final=True)
    assert model["blocks"] == pick.load()["blocks"]
    for part in ("cross_validated", "final", "final_new_failures"):
        for name, found in results[part]["found"].items():
            assert again[part]["found"][name] == pytest.approx(found, abs=0.006)
