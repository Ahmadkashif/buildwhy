# Status

**State:** done.

**Tests:** `uv run pytest` from a clean copy: 22 passed, 1 skipped. The skipped test repeats the real run and needs LogChunks: `LOGCHUNKS=<folder> uv run pytest` gives 23 passed.

**Demo:** `uv run buildwhy demo`, offline, under a second, writes `demo/index.html`.

| Criterion | Evidence |
|---|---|
| 1. At most the lines asked for, true line numbers, clues, a warning | `test_never_shows_more_than_asked`, `test_line_numbers_match_the_file`, `test_show_command`, `test_says_so_when_nothing_stands_out` |
| 2. Finds a reason under later errors | `test_finds_a_reason_buried_under_later_errors` |
| 3. Fair comparison on LogChunks | `test_published_results_repeat`, `test_around_uses_the_last_error_and_keeps_its_size`, `test_marks_are_found_by_place_and_not_by_loose_text` |
| 4. Split by project | `test_the_split_is_by_project_and_ignores_order`, `test_fitting_learns_from_marks_and_leaves_the_tested_project_out` |
| 5. Reading share reported | `test_claims_match_the_results` |
| 6. Close simple rule is named | `test_claims_match_the_results`, the "fair warning" on the page |
| 7. Self-contained, labelled page, no real logs | `test_demo_is_self_contained_and_labelled`, page viewed at 1100 and 500 pixels wide |

**Known gaps**

- No clear lead over "the 30 lines before the service says the command failed": +5.1 points, 95% interval -5.9 to +16.1.
- The set-aside projects were scored twice, because a labelling fault was found after the first time. The README says so.
- It showed the reason in none of the php-src logs and in 1 of 10 for scala and finagle.
- Logs from Travis CI up to 2019 only.
