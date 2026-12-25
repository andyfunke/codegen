# Codegen

Writes the code of a feature from its rows, in Python, TypeScript and HTML. No model runs in here.

Horus is the rail: it hands out the job and runs the checks. Archimedes is the calculus: it says whether one answer fits, several or none. This repository is the engine: it lists the possible answers and writes the text of the one that fits.

`engine.py JOB.json` is the only way in. Its head says what a job holds and what comes back. Each module in `emit/` writes one kind of text.

Tests: `ARCHIMEDES=.../archimedes.py LEGIS=.../legis/scripts python3 -m unittest discover -s tests`

`ARCHIMEDES` comes from [Archimedes](https://github.com/andyfunke/archimedes) and `LEGIS` from [Legis](https://github.com/andyfunke/legis) (`skills/legis/scripts`). The engine needs newer versions of both than those published so far: an `archimedes.py` with `fit` (after `f93c200`), and a Legis with `holes.py`, `declarants.py` and `versions.py` (after `606fa97`). With the published ones most tests fail.
