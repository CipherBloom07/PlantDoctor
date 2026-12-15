import sys,unittest,tempfile,csv,hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"ml"))
from field_acceptance import FIELDS,read_manifest,score
class FieldAcceptanceTests(unittest.TestCase):
    def test_sparse_and_overlap(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);p=root/"a.jpg";p.write_bytes(b"fixture not an actual image")
            h=hashlib.sha256(p.read_bytes()).hexdigest();m=root/"field.csv"
            with m.open("w",newline="") as f:
                w=csv.DictWriter(f,fieldnames=FIELDS);w.writeheader();w.writerow(dict(path="a.jpg",label="beans_healthy",capture_group="G1",site_code="S1",country="ZW",reviewer="fixture",review_evidence="fixture",permission_status="EXPLICIT_CONSENT_RECORDED",sha256=h,independent_test="true"))
            _,r=read_manifest(m,root,"beans",set())
            self.assertFalse(r["coverage_ready"])
            with self.assertRaisesRegex(ValueError,"overlap"):read_manifest(m,root,"beans",{h})
    def test_disabled_and_negative(self):
        p=[[.98,.02],[.99,.01],[.1,.9]]
        truth=["beans_healthy","non_plant","beans_1"]
        r=score(p,truth,["beans_healthy","beans_1"],{"enabled":False,"confidence":1,"margin":1})
        self.assertEqual(r["accepted"],0);self.assertIsNone(r["accepted_accuracy"]);self.assertEqual(r["supported_raw_accuracy"],1)
        r=score(p,truth,["beans_healthy","beans_1"],{"enabled":True,"confidence":.8,"margin":.2})
        self.assertEqual(r["by_label"]["non_plant"]["accepted_as_healthy"],1)
