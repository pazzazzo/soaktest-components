"""Validate component sheets against schema/component.schema.json."""
import json
import re
import sys
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator

SCHEMA_PATH = Path(__file__).parents[1] / "schema/component.schema.json"


def normalize(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def _unsourced(node, path: str, out: list[str]) -> None:
    if isinstance(node, dict):
        if "source" in node and node["source"] is None:
            vals = [node.get(k) for k in ("min", "typ", "max")]
            vals += [(node.get("otherwise") or {}).get(k) for k in ("min", "max")]
            if any(v is not None for v in vals):
                out.append(f"{path}: valeur sans source")
        for k, v in node.items():
            _unsourced(v, f"{path}/{k}" if path else str(k), out)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            _unsourced(v, f"{path}/{i}" if path else str(i), out)


def validate_sheet(data: dict, schema: dict) -> list[str]:
    errs = sorted(
        (("/".join(map(str, e.absolute_path)) or "(racine)", e.message)
         for e in Draft202012Validator(schema).iter_errors(data)),
        key=lambda x: x[0],
    )
    out = [f"{p}: {m}" for p, m in errs]
    src: list[str] = []
    _unsourced(data, "", src)
    out += src
    if not isinstance(data, dict):
        return out
    pins = data.get("pins")
    pins = pins if isinstance(pins, list) else []
    numbers = [p["number"] for p in pins if isinstance(p, dict) and "number" in p]
    seen: set = set()
    for n in numbers:
        if n in seen:
            out.append(f"numéro de pin en double : {n}")
        seen.add(n)
    model = data.get("electrical_model")
    terminals = model.get("terminals") if isinstance(model, dict) else None
    if isinstance(terminals, dict):
        for name, n in terminals.items():
            if n not in seen:
                out.append(f"terminal {name} → pin {n} inexistant")
    return out


def validate_repo(root: Path, schema_path: Path = SCHEMA_PATH) -> list[str]:
    schema = json.loads(schema_path.read_text())
    files = sorted([*root.glob("components/**/*.yaml"), *root.glob("generic/*.yaml")])
    errors: list[str] = []
    owners: dict[tuple[str, str], str] = {}
    for f in files:
        rel = f.relative_to(root).as_posix()
        try:
            data = yaml.safe_load(f.read_text())
        except (yaml.YAMLError, UnicodeDecodeError) as exc:
            errors.append(f"{rel}: YAML invalide : {exc}")
            continue
        errors += [f"{rel}: {e}" for e in validate_sheet(data, schema)]
        ident = data.get("id") if isinstance(data, dict) else None
        if not (isinstance(ident, dict) and isinstance(ident.get("manufacturer"), str)
                and isinstance(ident.get("mpn"), str)):
            continue
        mk, pk = normalize(ident["manufacturer"]), normalize(ident["mpn"])
        expected = f"generic/{pk}.yaml" if mk == "generic" else f"components/{mk}/{pk}.yaml"
        if rel != expected:
            errors.append(f"{rel}: chemin attendu {expected}")
        aliases = [a for a in ident.get("aliases") or [] if isinstance(a, str)]
        for key in dict.fromkeys(normalize(x) for x in [ident["mpn"], *aliases]):
            other = owners.setdefault((mk, key), rel)
            if other != rel:
                errors.append(f"{rel}: doublon de (fabricant, MPN) {mk}/{key} avec {other}")
    return errors


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    root = Path(args[0]) if args else Path(__file__).parents[1]
    errors = validate_repo(root)
    for e in errors:
        print(e)
    if errors:
        return 1
    n = len(list(root.glob("components/**/*.yaml"))) + len(list(root.glob("generic/*.yaml")))
    print(f"OK : {n} fiches")
    return 0


if __name__ == "__main__":
    sys.exit(main())
