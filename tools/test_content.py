import copy
import json
import unittest
from pathlib import Path
from validate_content import validate

class ContentTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((Path(__file__).resolve().parents[1] / "app/src/main/assets/knowledge_base.json").read_text(encoding="utf-8"))
    def test_draft(self):
        self.assertEqual(validate(self.data), (5, 20))
    def test_release_block(self):
        with self.assertRaises(ValueError):
            validate(self.data, True)
    def test_unsafe_dose(self):
        altered = copy.deepcopy(self.data)
        altered["problems"][0]["chemical"]["dose_16l"] = "unsafe invented value"
        with self.assertRaises(ValueError):
            validate(altered)
    def test_display_block(self):
        self.data["problems"][0]["chemical"]["display_allowed"] = True
        with self.assertRaises(ValueError):
            validate(self.data)
if __name__ == "__main__":
    unittest.main()
