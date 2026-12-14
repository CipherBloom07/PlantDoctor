import copy
import json
import unittest
from pathlib import Path
from validate_handbook import validate,ROOT
class HandbookTests(unittest.TestCase):
    def setUp(self):
        self.pack=json.loads((ROOT/"handbook_education.json").read_text(encoding="utf-8"))
        self.kb=json.loads((ROOT/"knowledge_base.json").read_text(encoding="utf-8"))
    def test_all_twenty_entries(self):
        self.assertEqual(validate(self.pack,self.kb),20)
    def test_treatment_authorization_refused(self):
        self.pack["entries"][0]["treatment_authorized"]=True
        with self.assertRaises(ValueError):validate(self.pack,self.kb)
    def test_fake_review_refused(self):
        self.pack["reviewer"]="someone"
        with self.assertRaises(ValueError):validate(self.pack,self.kb)
    def test_missing_and_wrong_crop_refused(self):
        bad=copy.deepcopy(self.pack);bad["entries"].pop()
        with self.assertRaises(ValueError):validate(bad,self.kb)
        self.pack["entries"][0]["crop_id"]="tomato"
        with self.assertRaises(ValueError):validate(self.pack,self.kb)
    def test_extra_prescription_field_refused(self):
        self.pack["entries"][0]["chemical"]={}
        with self.assertRaises(ValueError):validate(self.pack,self.kb)
