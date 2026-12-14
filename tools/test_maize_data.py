import csv
import hashlib
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"ml"))
from maize_data import safe_extract_zip,inventory,export_review,validate_maize_manifest,REVIEW_FIELDS
from maize_dataverse import SOURCES,dataset_metadata

class MaizeDataTests(unittest.TestCase):
    def test_source_allowlist_and_taxonomy(self):
        self.assertEqual(SOURCES["makerere"]["license"],"CC0-1.0")
        self.assertEqual(SOURCES["karaagro"]["license"],"CC0-1.0")
        taxonomy=json.loads((Path(__file__).resolve().parents[1]/"ml/maize_labels.json").read_text())
        self.assertIn("maize_leaf_blight_unspecified",taxonomy["labels"])
        self.assertIn("maize_northern_leaf_blight",taxonomy["labels"])
        self.assertNotEqual("maize_leaf_blight_unspecified","maize_northern_leaf_blight")
    def test_dataverse_metadata_parser_and_file_identity(self):
        from unittest.mock import patch
        import json as js
        payload={"status":"OK","data":{"latestVersion":{"versionNumber":2,"releaseTime":"2026-01-01",
          "files":[{"dataFile":{"id":12,"filename":"healthy.zip","filesize":123,"md5":"a"*32},"directoryLabel":"healthy"}]}}}
        class Response:
            def __enter__(self): return self
            def __exit__(self,*a): pass
            def read(self,n): return js.dumps(payload).encode()
        with patch("maize_dataverse._request",return_value=Response()):
            meta=dataset_metadata("makerere")
        self.assertEqual(meta["files"][0]["id"],12)
        self.assertEqual(meta["files"][0]["filename"],"healthy.zip")
        self.assertEqual(meta["declared_license"],"CC0-1.0")
    def test_safe_zip_extraction_and_path_traversal(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);good=root/"good.zip"
            with zipfile.ZipFile(good,"w") as z: z.writestr("makerere/healthy/leaf.jpg",b"image")
            dest=root/"extracted"
            result=safe_extract_zip(good,dest)
            self.assertEqual(result["status"],"EXTRACTED_TO_QUARANTINE")
            self.assertEqual((dest/"makerere/healthy/leaf.jpg").read_bytes(),b"image")
            bad=root/"bad.zip"
            with zipfile.ZipFile(bad,"w") as z: z.writestr("../escape.jpg",b"bad")
            with self.assertRaisesRegex(ValueError,"Unsafe"):
                safe_extract_zip(bad,root/"badout")
            self.assertFalse((root/"escape.jpg").exists())
    def test_inventory_never_assigns_labels_or_approves(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);folder=root/"makerere"/"Maize Streak Virus";folder.mkdir(parents=True)
            (folder/"one.jpg").write_bytes(b"image")
            (folder/"two.jpg").write_bytes(b"image")
            review=root/"review.csv";report=root/"coverage.json"
            result=inventory(root,review,report)
            self.assertEqual(result["candidate_count"],2)
            self.assertEqual(result["approved_count"],0)
            with review.open(newline="") as f: rows=list(csv.DictReader(f))
            self.assertTrue(all(r["review_status"]=="PENDING" and not r["proposed_label"] and not r["reviewer"] for r in rows))
            self.assertEqual(sum(bool(r["duplicate_of"]) for r in rows),1)
    def test_unreviewed_rows_cannot_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);folder=root/"src"/"healthy";folder.mkdir(parents=True)
            (folder/"one.jpg").write_bytes(b"img")
            review=root/"review.csv";report=root/"report.json"
            inventory(root,review,report)
            with self.assertRaisesRegex(ValueError,"No approved"):
                export_review(review,root,root/"manifest.csv","ml/maize_pilot_labels.json")
    def test_test_rows_must_be_zimbabwe_field_images(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);image=root/"test.jpg";image.write_bytes(b"img")
            manifest=root/"m.csv"
            fields=["path","label","source","license","reviewer","group_id","split","sha256","field_image","consent_status","country","review_evidence","license_evidence"]
            row={"path":"test.jpg","label":"maize_healthy","source":"local","license":"CC BY 4.0",
                 "reviewer":"expert","group_id":"plot1","split":"test","sha256":hashlib.sha256(b"img").hexdigest(),
                 "field_image":"true","consent_status":"EXPLICIT_CONSENT_RECORDED","country":"GH",
                 "review_evidence":"reviewed","license_evidence":"permission"}
            with manifest.open("w",newline="") as f:
                w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerow(row)
            with self.assertRaisesRegex(ValueError,"Zimbabwe"):
                validate_maize_manifest(manifest,root,{"maize_healthy"})
    def test_group_leakage_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);fields=["path","label","source","license","reviewer","group_id","split","sha256","field_image","consent_status","country","review_evidence","license_evidence"]
            rows=[]
            for name,split in [("a.jpg","train"),("b.jpg","validation")]:
                data=name.encode();(root/name).write_bytes(data)
                rows.append({"path":name,"label":"maize_healthy","source":"local","license":"CC0-1.0",
                    "reviewer":"expert","group_id":"same_capture","split":split,"sha256":hashlib.sha256(data).hexdigest(),
                    "field_image":"true","consent_status":"EXPLICIT_CONSENT_RECORDED","country":"ZW",
                    "review_evidence":"expert review","license_evidence":"consent record"})
            # Supply every class and split is deliberately impossible with this incomplete one-class fixture.
            manifest=root/"manifest.csv"
            with manifest.open("w",newline="") as f:
                w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
            with self.assertRaisesRegex(ValueError,"capture group crosses splits"):
                validate_maize_manifest(manifest,root,{"maize_healthy"})
