import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"ml"))
from maize_three_class_audit import ARCHIVES,select_archives,RECORD

class MaizeThreeClassTests(unittest.TestCase):
    def fixture(self):
        return {"id":RECORD,"metadata":{"license":{"id":"cc-by-4.0"}},
                "files":[{"key":name,"size":100,"checksum":"md5:"+md5}
                         for name,md5,_ in ARCHIVES.values()]}
    def test_exact_three_class_metadata(self):
        self.assertEqual(set(select_archives(self.fixture())),set(ARCHIVES))
    def test_missing_or_changed_file_fails(self):
        r=self.fixture();r["files"].pop()
        with self.assertRaises(ValueError):select_archives(r)
        r=self.fixture();r["files"][0]["checksum"]="md5:"+"0"*32
        with self.assertRaises(ValueError):select_archives(r)
    def test_license_and_size(self):
        r=self.fixture();r["metadata"]["license"]={"id":"unknown"}
        with self.assertRaises(ValueError):select_archives(r)
        r=self.fixture();r["files"][0]["size"]=9_000_000_000
        with self.assertRaises(ValueError):select_archives(r)
