"""Ensure complete Shona draft UI coverage and observation translation mapping."""
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]/"app/src/main"
def validate():
    def strings(path):
        entries=ET.parse(path).getroot().findall("string")
        result={r.attrib["name"]:r.text or "" for r in entries}
        if len(result)!=len(entries):raise ValueError("Duplicate strings")
        return result
    en=strings(ROOT/"res/values/strings.xml")
    sn=strings(ROOT/"res/values-b+sn/strings.xml")
    if set(en)!=set(sn):raise ValueError("Shona resource mismatch: "+str(set(en)^set(sn)))
    for key in en:
        if not sn[key].strip():raise ValueError("Empty Shona resource "+key)
        if sorted(re.findall(r"%\d+\$[ds]",en[key]))!=sorted(re.findall(r"%\d+\$[ds]",sn[key])):raise ValueError("Format mismatch "+key)
    kb=json.loads((ROOT/"assets/knowledge_base.json").read_text(encoding="utf-8"))
    pack=json.loads((ROOT/"assets/handbook_sn.json").read_text(encoding="utf-8"))
    if pack["language"]!="sn" or pack["status"]!="DRAFT_TRANSLATION" or pack["reviewer"] is not None or pack["reviewed_at"] is not None:raise ValueError("False translation approval")
    expected={(p["id"],p["crop_id"]) for p in kb["problems"]}
    found=set()
    for row in pack["entries"]:
        if set(row)!={"problem_id","crop_id","signs","observation"}:raise ValueError("Unexpected translation fields")
        key=(row["problem_id"],row["crop_id"])
        if key in found or key not in expected:raise ValueError("Invalid translation mapping")
        if not all(isinstance(row[f],str) and row[f].strip() for f in ("signs","observation")):raise ValueError("Missing translation")
        found.add(key)
    if found!=expected:raise ValueError("Incomplete translation pack")
    return len(sn),len(found)
if __name__=="__main__":print("Shona draft UI and observation entries:",validate())
