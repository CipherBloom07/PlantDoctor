"""Check education pack coverage and strict separation from approved treatments."""
import json
from pathlib import Path
from urllib.parse import urlsplit
ROOT=Path(__file__).resolve().parents[1]/"app/src/main/assets"
FIELDS={"problem_id","crop_id","kind","signs","explanation","observation","prevention","source_title","source_url","status","treatment_authorized"}
def validate(pack,kb):
    if set(pack)!={"schema_version","content_version","status","reviewer","reviewed_at","treatment_authorized","entries"}:
        raise ValueError("Unexpected educational pack fields")
    if (pack["schema_version"]!=1 or pack["status"]!="SOURCE_LINKED_DRAFT" or pack["reviewer"] is not None or
        pack["reviewed_at"] is not None or pack["treatment_authorized"] is not False):
        raise ValueError("Educational pack cannot claim approval")
    expected={p["id"]:p["crop_id"] for p in kb["problems"]}
    seen=set()
    for r in pack["entries"]:
        if set(r)!=FIELDS or r["status"]!="SOURCE_LINKED_DRAFT" or r["treatment_authorized"] is not False:
            raise ValueError("Unexpected fields or treatment authorization")
        pid=r["problem_id"]
        if pid in seen or pid not in expected or expected[pid]!=r["crop_id"]:
            raise ValueError("Wrong or duplicate crop/problem mapping")
        seen.add(pid)
        for f in ("kind","signs","explanation","observation","prevention","source_title","source_url"):
            if not isinstance(r[f],str) or not r[f].strip() or len(r[f])>1000:raise ValueError("Missing educational field: "+f)
        u=urlsplit(r["source_url"])
        if u.scheme!="https" or not u.hostname or u.username or u.password:raise ValueError("Invalid source URL")
    if seen!=set(expected):raise ValueError("Missing education entries")
    return len(seen)
if __name__=="__main__":
    print("Educational entries validated:",validate(json.loads((ROOT/"handbook_education.json").read_text(encoding="utf-8")),json.loads((ROOT/"knowledge_base.json").read_text(encoding="utf-8"))))
