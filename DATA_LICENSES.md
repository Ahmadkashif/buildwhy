# Data sources

## LogChunks 1.0.0

- Source: https://zenodo.org/records/3632351, file `LogChunks.zip` (24 MB)
- Authors: Carolin Brandt, Annibale Panichella, Moritz Beller. "LogChunks: A Data Set for Build Log Analysis", 2020, https://doi.org/10.5281/zenodo.3632351
- Licence, quoted from that page: "Creative Commons Attribution 4.0 International", https://creativecommons.org/licenses/by/4.0/
- Fetched: 2026-12-31, once, from the official download link.
- In this repo: no logs and no marked lines, because logs can hold names, addresses or passwords. `src/buildwhy/data/model.json` holds the fitted weights. `results.json` holds scores, and the names of the public projects they belong to.
- Changes made: the marked text was matched back to line positions, each line was turned into yes-or-no clues, and the results were summed up into the scores shown.

## Made-up data

Every log in the demo and in the tests is invented, and so are the projects in them.
