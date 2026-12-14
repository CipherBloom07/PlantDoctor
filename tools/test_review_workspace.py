import csv
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"ml"))
from review_workspace import merge,read_rows,audit,write_new
from inventory import inventory

class ReviewWorkspaceTests(unittest.TestCase):
    def test_expansion_preserves_existing_review(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            p=root/"makerere"/"train"/"healthy"/"one.jpg"
            p.parent.mkdir(parents=True);p.write_bytes(b"fixture-one")
            existing=root/"review.csv"
            inventory(root,existing,root/"report.json")
            rows=read_rows(existing)
            rows[0]["review_status"]="REJECTED"
            old=root/"reviewed.csv";write_new(old,rows)
            q=root/"field_collection"/"maize_1"/"two.jpg"
            q.parent.mkdir(parents=True);q.write_bytes(b"fixture-two")
            out=root/"expanded.csv"
            result=merge(root,old,out)
            self.assertEqual(result["candidate_count"],2)
            self.assertEqual(result["statuses"]["REJECTED"],1)
            self.assertFalse(result["engineering_minimum_met"])
            self.assertEqual(read_rows(old)[0]["review_status"],"REJECTED")
    def test_conflicting_labels_excluded(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            for label,data in [("maize_1",b"same"),("maize_2",b"same"),("maize_3",b"unique")]:
                p=root/"field_collection"/label/"image.jpg"
                p.parent.mkdir(parents=True);p.write_bytes(data)
            report=inventory(root,root/"review.csv",root/"report.json")
            self.assertEqual(report["candidate_count"],1)
            self.assertEqual(len(report["conflicting_duplicate_hashes"]),1)
    def test_incomplete_approval_fails(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            p=root/"field_collection"/"unknown"/"one.jpg"
            p.parent.mkdir(parents=True);p.write_bytes(b"fixture")
            inventory(root,root/"review.csv",root/"report.json")
            rows=read_rows(root/"review.csv");rows[0]["review_status"]="APPROVED"
            result=audit(rows,root)
            self.assertTrue(result["issues"])
            self.assertFalse(result["engineering_minimum_met"])
