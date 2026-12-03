import copy
import json
from pathlib import Path

import pytest
import yaml
from jsonschema import Draft202012Validator

from tools.validate import normalize, validate_repo, validate_sheet


def make_tree(root: Path, files: dict[str, dict]) -> Path:
    for rel, data in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(yaml.safe_dump(data, allow_unicode=True))
    return root


REPO = Path(__file__).parents[1]
SCHEMA = json.loads((REPO / "schema/component.schema.json").read_text())
LM = yaml.safe_load((REPO / "tests/fixtures/lm1117imp-3-3.yaml").read_text())
LM_PATH = "components/texas-instruments/lm1117imp-3-3.yaml"

def test_schema_is_valid_2020_12():
    Draft202012Validator.check_schema(SCHEMA)

def test_repo_tree_is_valid():
    assert validate_repo(REPO) == []

def test_valid_fixture(tmp_path):
    assert validate_repo(make_tree(tmp_path, {LM_PATH: LM})) == []

def test_normalize():
    assert normalize("Texas Instruments") == "texas-instruments"
    assert normalize("LM1117IMP-3.3") == "lm1117imp-3-3"

def test_value_without_source(tmp_path):
    d = copy.deepcopy(LM); d["pins"][2]["limits"]["voltage"]["source"] = None
    assert f"{LM_PATH}: pins/2/limits/voltage: valeur sans source" in validate_repo(make_tree(tmp_path, {LM_PATH: d}))

def test_note_source_accepted():
    d = copy.deepcopy(LM); d["pins"][2]["limits"]["voltage"]["source"] = {"note": "mesuré"}
    assert validate_sheet(d, SCHEMA) == []

def test_wrong_path(tmp_path):
    errs = validate_repo(make_tree(tmp_path, {"components/ti/lm1117.yaml": LM}))
    assert f"components/ti/lm1117.yaml: chemin attendu {LM_PATH}" in errs

def test_generic_manufacturer_reserved(tmp_path):
    d = copy.deepcopy(LM); d["id"]["manufacturer"] = "Generic"; d["id"]["mpn"] = "x"
    assert "components/generic/x.yaml: chemin attendu generic/x.yaml" in validate_repo(make_tree(tmp_path, {"components/generic/x.yaml": d}))

def test_duplicate_alias(tmp_path):
    b = copy.deepcopy(LM); b["id"]["mpn"] = "LM1117-3.3"; b["id"]["aliases"] = []
    errs = validate_repo(make_tree(tmp_path, {LM_PATH: LM, "components/texas-instruments/lm1117-3-3.yaml": b}))
    assert any("doublon de (fabricant, MPN) texas-instruments/lm1117-3-3" in e for e in errs)

def test_duplicate_pin_number():
    d = copy.deepcopy(LM); d["pins"][3]["number"] = "3"
    assert "numéro de pin en double : 3" in validate_sheet(d, SCHEMA)

def test_terminal_to_missing_pin():
    d = copy.deepcopy(LM); d["electrical_model"]["terminals"]["vin"] = "9"
    assert "terminal vin → pin 9 inexistant" in validate_sheet(d, SCHEMA)

def test_unknown_model_type_rejected():
    d = copy.deepcopy(LM); d["electrical_model"]["type"] = "triac"
    assert any(e.startswith("electrical_model/type:") for e in validate_sheet(d, SCHEMA))

def test_missing_required_param_rejected():
    d = copy.deepcopy(LM); del d["electrical_model"]["params"]["dropout"]
    assert any(e.startswith("electrical_model/params:") for e in validate_sheet(d, SCHEMA))

def test_when_pin_required_for_pin_quantity():
    d = copy.deepcopy(LM); del d["failure_modes"][0]["when"]["pin"]
    assert any(e.startswith("failure_modes/0/when:") for e in validate_sheet(d, SCHEMA))

def test_unsafe_yaml_tag_rejected(tmp_path):
    root = tmp_path / "r"; (root / "generic").mkdir(parents=True)
    (root / "generic/x.yaml").write_text("!!python/object/apply:os.system ['echo hi']\n")
    assert any("YAML invalide" in e for e in validate_repo(root))


R_TABLE = {"0201": (0.05, 25), "0402": (0.063, 50), "0603": (0.1, 75), "0805": (0.125, 150),
           "1206": (0.25, 200), "1210": (0.5, 200), "2010": (0.75, 200), "2512": (1.0, 200)}

@pytest.mark.parametrize("pkg", R_TABLE)
def test_generic_resistor_values(pkg):
    d = yaml.safe_load((REPO / f"generic/resistor-{pkg}.yaml").read_text())
    power, vmax = R_TABLE[pkg]
    assert d["package"] == pkg and d["id"] == {"manufacturer": "Generic", "mpn": f"resistor-{pkg}"}
    assert d["package_limits"]["power_max"]["max"] == power
    assert d["package_limits"]["power_max"]["derating"] == [{"temp": 70, "factor": 1.0}, {"temp": 155, "factor": 0.0}]
    assert d["package_limits"]["tj_max"]["max"] == 155
    assert d["electrical_model"]["params"]["voltage_max"]["max"] == vmax
    assert d["electrical_model"]["params"]["resistance"] == {"source": None}

@pytest.mark.parametrize("pkg", ["0201", "0402", "0603", "0805", "1206", "1210"])
def test_generic_capacitor_values(pkg):
    p = yaml.safe_load((REPO / f"generic/capacitor-ceramic-{pkg}.yaml").read_text())["electrical_model"]["params"]
    assert p["voltage_rating"] == {"source": None} and p["temperature_max"] == {"source": None}
    assert p["capacitance"] == {"source": None}
