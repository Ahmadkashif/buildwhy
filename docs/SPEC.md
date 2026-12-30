# buildwhy: spec

**User:** a developer whose build just failed and who faces a log of a thousand lines or more.

**Core idea:** score every line by plain clues, and show the few blocks most likely to say why the build failed.

## Criteria

1. `show` reads a log from a file or a pipe and prints at most the number of lines asked for, with their true line numbers. It names its clues on request, and says so when no line stands out.
2. It finds a reason that is followed by later, unrelated errors.
3. It is measured on LogChunks and compared with the lines around the last "error" or "fail", the last lines, and the lines before the bad exit. Every method shows the same number of lines.
4. Projects are never split between fitting and testing. 20 projects are set aside and scored once, at the end.
5. The share of a log that a person still has to read is reported.
6. If a simple rule is not clearly beaten, the README and the page say so.
7. `demo` works offline and writes one self-contained page. Recorded results and made-up logs are both labelled. No real log is in the repo.

## Out of scope

Explaining or fixing the failure, grouping failures over many builds, spotting flaky tests, hiding passwords, and connectors to build services.
