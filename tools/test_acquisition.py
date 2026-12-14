import csv
import hashlib
import io
from unittest.mock import patch
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"ml"))
from acquire_makerere import extract, verify_archive, EXPECTED, URLS, download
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

    def test_resume_after_timeout(self):
        class Response(io.BytesIO):
            def __init__(self, data, status, headers, fail=False):
                super().__init__(data)
                self.status, self.headers, self.fail = status, headers, fail
            def read1(self, n):
                if self.fail and self.tell() >= 3:
                    raise TimeoutError("fixture")
                return self.read(3)
        payload = b"abcdefgh"
        expected = (len(payload), hashlib.sha256(payload).hexdigest())
        with tempfile.TemporaryDirectory() as tmp, patch.dict(EXPECTED, {"train":expected}), patch("acquire_makerere.time.sleep"):
            requests = []
            def fake_open(req, timeout):
                requests.append(req.get_header("Range"))
                if len(requests) == 1:
                    return Response(payload[:3],200,{},True)
                return Response(payload[3:],206,{"Content-Range":"bytes 3-7/8"})
            with patch("acquire_makerere.urllib.request.urlopen", side_effect=fake_open):
                result = download("train", URLS["train"], Path(tmp), attempts=2)
                self.assertEqual(result.read_bytes(),payload)
                self.assertEqual(requests,[None,"bytes=3-"])
                self.assertEqual(download("train", URLS["train"], Path(tmp)), result)
    def test_range_ignored_restarts_not_appends(self):
        class Response(io.BytesIO):
            status = 200
            headers = {}
        payload = b"abcdef"
        with tempfile.TemporaryDirectory() as tmp, patch.dict(EXPECTED, {"train":(6,hashlib.sha256(payload).hexdigest())}):
            cache = Path(tmp)
            (cache/"train.zip.part").write_bytes(b"abc")
            with patch("acquire_makerere.urllib.request.urlopen", return_value=Response(payload)):
                self.assertEqual(download("train", URLS["train"],cache).read_bytes(),payload)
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
