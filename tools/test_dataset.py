import csv
import hashlib
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ml"))
from validate_dataset import validate, FIELDS

class DatasetTests(unittest.TestCase):
    def test_manifest_and_group_leakage(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            manifest = root / "manifest.csv"
            rows = []
            for split in ("train", "validation", "test"):
                path = root / (split + ".jpg")
                data = split.encode()
                path.write_bytes(data)
                rows.append(dict(path=path.name,label="unknown",source="synthetic-test",license="test-fixture",reviewer="test-fixture",group_id=split,split=split,sha256=hashlib.sha256(data).hexdigest(),field_image="true",consent_status="PUBLIC_LICENSE_REVIEWED"))
            def write():
                with manifest.open("w", newline="", encoding="utf-8") as f:
                    w = csv.DictWriter(f, fieldnames=sorted(FIELDS)); w.writeheader(); w.writerows(rows)
            write()
            self.assertEqual(validate(manifest, root, {"unknown"}), 3)
            rows[1]["group_id"] = "train"
            write()
            with self.assertRaisesRegex(ValueError, "crosses splits"):
                validate(manifest, root, {"unknown"})
