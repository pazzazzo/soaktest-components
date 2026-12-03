# soaktest-components

Community component sheets for SoakTest, a local open-source PCB safety simulator. This repo holds the sheet format (`schema/component.schema.json`, the source of truth), the generic passive sheets, and the validator run by CI.

## Layout

- `components/<manufacturer>/<mpn>.yaml`: one sheet per component, with `<manufacturer>` and `<mpn>` normalized (lowercase, runs of non-alphanumerics become `-`).
- `generic/<name>.yaml`: generic passives (maintainer-only).
- `schema/component.schema.json`: JSON Schema 2020-12 for sheets.
- `tools/validate.py`: validator.

## Local check

```
pip install "jsonschema>=4.18" "PyYAML>=6" pytest ruff && python tools/validate.py
```

## Licence

CC-BY-4.0, see `LICENSE`.
