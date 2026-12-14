"""Validate draft knowledge base; production mode fails closed until a reviewed schema is implemented."""
import argparse
import json
from pathlib import Path

PLACEHOLDER = "TO BE VERIFIED BY AGRITEX / A QUALIFIED AGRONOMIST"
def validate(data, release=False):
    if release:
        raise ValueError("Release blocked: reviewed content and signed-pack workflow not implemented")
    if data.get("schema_version") != 1:
        raise ValueError("Unsupported schema")
    crops = data["crops"]
    ids = {c["id"] for c in crops}
    if len(ids) != len(crops) or len(crops) != 5:
        raise ValueError("Expected five unique crops")
    problems = data["problems"]
    if len(problems) != 20 or len({p["id"] for p in problems}) != len(problems):
        raise ValueError("Expected twenty unique problems")
    for p in problems:
        if p["crop_id"] not in ids or not p["name"] or p["verification"] != "UNVERIFIED":
            raise ValueError("Invalid or incorrectly verified draft problem")
        if p["source"] is not None or p["reviewer"] is not None:
            raise ValueError("Draft must not imply a source or reviewer")
        treatment = p["chemical"]
        if treatment.get("status") != "UNVERIFIED" or treatment.get("display_allowed") is not False:
            raise ValueError("Draft chemical advice must be withheld")
        for key in ("active_ingredient","product","dose_16l","dose_ha","interval","number_of_sprays","pre_harvest_interval","ppe","restrictions"):
            if treatment.get(key) != PLACEHOLDER:
                raise ValueError("Unverified chemical field: " + key)
    return len(crops), len(problems)
if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--release", action="store_true")
    args = parser.parse_args()
    path = Path(__file__).resolve().parents[1] / "app/src/main/assets/knowledge_base.json"
    print("Content validation:", validate(json.loads(path.read_text(encoding="utf-8")), args.release))
