# buildwhy

When a build fails, the computer prints hundreds or thousands of lines, and only a few say what went wrong. buildwhy reads the log and shows you at most 30 lines, picked from the places most likely to hold the reason.

![The demo page](demo/screenshot.png)

## Quick start

```sh
uv run buildwhy demo                 # offline, writes demo/index.html
uv run buildwhy show build.log
some-build 2>&1 | uv run buildwhy show - --lines 20 --why
uv run pytest
```

`--why` names the clues behind each block of lines. The logs in the demo and the tests are made up.

## How it works

1. Colours are removed and empty lines dropped.
2. Each line gets yes-or-no clues: does it name an exception, a file and line, something expected and something else found? Is it red? What is around it? How far is it from the line where the build service says a command failed?
3. Each clue has a weight. The weights come from a small logistic regression that fits in a few seconds. They are in `model.json` and you can read them.
4. The three best blocks of ten neighbouring lines are shown.

No language model is used, and nothing leaves your computer.

## Measured results

LogChunks holds 797 real failed builds from 80 open-source projects, where a person marked the lines that say why. 20 projects were set aside, and the weights were fitted on the other 60. The table shows the share of the 199 usable logs from those 20 projects where at least half of the marked lines are shown. Every method shows the same number of lines, and every project counts the same.

| Lines shown | 10 | 20 | 30 | 50 |
|---|---|---|---|---|
| **buildwhy** | 52.4% | 65.9% | 71.9% | 78.4% |
| Around last error or fail | 16.0% | 30.0% | 36.0% | 40.0% |
| Last lines | 24.0% | 33.5% | 42.5% | 50.5% |
| Before the bad exit | 42.7% | 60.9% | 66.9% | 70.4% |

- **It clearly beats the two usual habits.** At 30 lines it leads the block around the last "error" or "fail" by 35.9 points (95% interval 16.0 to 55.4) and the last lines by 29.4 points (12.4 to 47.9).
- **It does not clearly beat a smarter one-line rule.** "Before the bad exit" shows the lines just before the build service first says that a command failed. buildwhy is 5.1 points ahead of it, but the 95% interval runs between -5.9 and +16.1, so that lead may be luck. On the 60 fitting projects, each scored by weights fitted without it, the lead was 7.9 points (1.1 to 15.0).
- **How much is left to read.** 30 lines are 2.6% of a log on average. If you read the whole log whenever the 30 lines miss, you read 30.3% of a log on average. It is 65.2% around the last error, 59.1% with the last lines and 35.2% before the bad exit.
- **No method can reach 100%.** Some reasons are too long: with 30 lines the most possible is 94.5%.
- **It differs a lot by project.** It showed the reason in none of the 10 php-src logs, and in 1 of 10 for both scala and finagle.
- **Repeated failures don't explain it.** Some set-aside logs fail with a message also seen in the fitting projects. Without those logs it is 71.6%, against 64.9% for "before the bad exit" (159 logs).

Repeat it with `uv run buildwhy bench <LogChunks folder> --final`. It takes under a minute on four cores.

### What was seen before the final score

The set-aside projects were chosen by a hash of their names and scored after every choice was made. They were in fact scored twice: a test then showed that some marked lines had been matched to the wrong copy of a repeated line. That was fixed and everything was fitted and scored again, with no change to the tool's design. At 30 lines buildwhy went from 72.4% to 71.9%, and the other rules did not move.

The set-aside projects were also not fully unseen by the author. Before the split was made, the two usual habits had been tried on all 80 projects, and one marked excerpt from each project had been read. The list of clues was written after that, so it may suit these projects a little too well.

## Limits

- The logs are from Travis CI, from 2019 and earlier. Other build services were not tested. The line that ends a failed step on GitHub Actions and GitLab is recognised, but only from its known wording.
- One person decided which lines count as the reason. Often another choice would be fair too.
- The marks are text without line numbers, so they were searched for in the logs. In 8 of 797 logs that failed, and those logs are left out.
- It always shows its best guess. It warns you when no line stands out, but a confident pick can be wrong too.
- It shows log lines as they are. If your log holds a password, the output can too.

## Data

[LogChunks](https://zenodo.org/records/3632351) by Carolin Brandt, Annibale Panichella and Moritz Beller, CC BY 4.0. No real log is in this repo, only fitted weights and scores. See [DATA_LICENSES.md](DATA_LICENSES.md). Code is MIT.
