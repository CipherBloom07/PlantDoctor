import hashlib
import random
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"ml"))
from maize_research_split import prepare,LABELS
from maize_acquisition_audit import get_json

class MaizeResearchTests(unittest.TestCase):
    def rows(self):
        rng=random.Random(5)
        return [{"path":f"{label}/{i}.jpg","label":label,"status":"PENDING",
                 "sha256":hashlib.sha256(f"{label}{i}".encode()).hexdigest(),
                 "dhash64":f"{rng.getrandbits(64):016x}"} for label in LABELS for i in range(50)]
    def test_deterministic_and_complete(self):
        rows=self.rows()
        a,report=prepare(rows)
        self.assertEqual(a,prepare(rows)[0])
        self.assertEqual(sum(len(x) for x in a.values()),150)
        self.assertTrue(all(len({y for _,y in x})==3 for x in a.values()))
    def test_near_hashes_stay_together(self):
        rows=self.rows();rows[1]["dhash64"]=f"{int(rows[0]['dhash64'],16)^1:016x}"
        split,_=prepare(rows)
        first=[s for s,items in split.items() if rows[0]["path"] in [p for p,_ in items]]
        second=[s for s,items in split.items() if rows[1]["path"] in [p for p,_ in items]]
        self.assertEqual(first,second)
    def test_cross_class_conflict_withheld(self):
        rows=self.rows();rows[50]["dhash64"]=rows[0]["dhash64"]
        _,r=prepare(rows)
        self.assertEqual(r["cross_class_near_hash_candidates_withheld"],2)
    def test_small_or_source_partition_fails(self):
        with self.assertRaises(ValueError):prepare(self.rows()[:5])
        rows=self.rows();rows[0]["path"]="train/"+rows[0]["path"]
        with self.assertRaisesRegex(ValueError,"Upstream partition"):prepare(rows)
    def test_metadata_503_retry(self):
        class Response:
            def __enter__(self):return self
            def __exit__(self,*a):pass
            def read(self,n):return b'{"ok":true}'
        error=HTTPError("https://zenodo.org/api/records/7729285",503,"temporary",{},None)
        with patch("maize_acquisition_audit.urllib.request.urlopen",side_effect=[error,Response()]) as f,patch("maize_acquisition_audit.time.sleep"):
            self.assertEqual(get_json("https://zenodo.org/api/records/7729285"),{"ok":True})
            self.assertEqual(f.call_count,2)
