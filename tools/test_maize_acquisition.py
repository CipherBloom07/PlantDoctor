import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"ml"))
from maize_acquisition_audit import select_yeesi,plan,RECORD,FILENAME,PINNED_MD5,LIMIT

class AcquisitionAuditTests(unittest.TestCase):
    def record(self):
        return {"id":RECORD,"metadata":{"license":{"id":"cc-by-4.0"}},
                "files":[{"key":FILENAME,"size":455000000,"checksum":"md5:"+PINNED_MD5}]}
    def test_pinned_source(self):
        self.assertEqual(select_yeesi(self.record())["filename"],FILENAME)
    def test_no_unknown_license(self):
        r=self.record();r["metadata"]["license"]={"id":"other"}
        with self.assertRaisesRegex(ValueError,"licence"):select_yeesi(r)
    def test_checksum_and_size_gate(self):
        r=self.record();r["files"][0]["size"]=LIMIT+1
        with self.assertRaises(ValueError):select_yeesi(r)
        r=self.record();r["files"][0]["checksum"]="md5:"+"0"*32
        with self.assertRaises(ValueError):select_yeesi(r)
    def test_catalogue_plan(self):
        r={"source":"karaagro","version":4,"declared_license":"CC0-1.0",
           "files":[{"filename":"big.rar","filesize":2*1024**3},{"filename":"small.zip","filesize":100}]}
        a=plan(r)["archives_by_size"]
        self.assertEqual(a[0]["filename"],"small.zip")
        self.assertTrue(a[0]["within_one_gib"])
        self.assertFalse(a[1]["within_one_gib"])
