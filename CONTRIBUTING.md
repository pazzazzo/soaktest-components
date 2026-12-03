# Contributing

- Every number has a `source` (datasheet page or a `note`).
- Unknown value: use `null`, never guess.
- Path naming: `components/<manufacturer>/<mpn>.yaml` with normalized keys (`python tools/validate.py` tells you the expected path).
- `reviewed: true` only after a human has checked the sheet against the datasheet.
- `generic/` is maintainer-only.
