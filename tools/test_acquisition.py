import csv
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"ml"))
from acquire_makerere import extract, verify_archive, EXPECTED, URLS
from inventory import inventory
from review_to_manifest import export

class AcquisitionTests(unittest.TestCase):
    def test_mirror_and_pinned_integrity(self):
        for split, (size, digest) in EXPECTED.items():
            self.assertIn("huggingface.co/datasets/AI-Lab-Makerere/beans/", URLS[split])
            verify_archive(split, size, digest)
            with self.assertRaisesRegex(ValueError, "mismatch"):
                verify_archive(split, size, "0"*64)
            with self.assertRaisesRegex(ValueError, "mismatch"):
                verify_archive(split, size-1, digest)

    def test_extract_and_inventory_stays_pending(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive = root/"test.zip"
            with zipfile.ZipFile(archive,"w") as z:
                for cls in ("healthy","bean_rust","angular_leaf_spot"):
                    z.writestr(f"train/{cls}/one.jpg",cls.encode())
            self.assertEqual(len(extract(archive,root/"makerere","train")),3)
            review,report = root/"review.csv",root/"report.json"
            result = inventory(root,review,report)
            self.assertEqual(result["candidate_count"],2)
            self.assertEqual(result["approved_count"],0)
            with review.open(newline="") as f:
                rows=list(csv.DictReader(f))
            self.assertTrue(all(r["review_status"]=="PENDING" and not r["reviewer"] for r in rows))
            with self.assertRaisesRegex(ValueError,"No approved"):
                export(review,root,root/"manifest.csv")
            with self.assertRaises(FileExistsError):
                inventory(root,review,report)
    def test_archive_traversal_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            archive=root/"bad.zip"
            with zipfile.ZipFile(archive,"w") as z:
                z.writestr("../healthy/one.jpg",b"fixture")
            with self.assertRaisesRegex(ValueError,"Unsafe"):
                extract(archive,root/"makerere","train")
