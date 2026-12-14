import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"ml"))
from tomato_source import selected,partition,CLASSES

class TomatoSourceTests(unittest.TestCase):
    def test_missing_and_cross_partition_groups(self):
        a="raw/color/Tomato___healthy/abc.jpg"
        b="raw/color/Tomato___healthy/def.jpg"
        c="raw/color/Tomato___Early_blight/missing.jpg"
        d="raw/color/Tomato___Late_blight/ok.jpg"
        rows,report=selected([a,c,d],[b],{"abc":["shared"],"def":["shared"],"ok":["late-1"]})
        self.assertEqual([r["path"] for r in rows],[d])
        self.assertEqual(report["missing_leaf_group_withheld"],1)
        self.assertEqual(report["conflicting_group_images_withheld"],2)
    def test_partition_respects_source_and_groups(self):
        rows=[]
        for cls in CLASSES:
            for i in range(50):
                rows.append({"class":cls,"group":f"{cls}-{i//2}","file":Path(f"{cls}-{i}.jpg"),"original_split":"train"})
            for i in range(10):
                rows.append({"class":cls,"group":f"{cls}-test-{i}","file":Path(f"{cls}-test-{i}.jpg"),"original_split":"test"})
        rows.append({"class":"Tomato___Bacterial_spot","group":"negative","file":Path("negative.jpg"),"path":"negative.jpg","original_split":"test"})
        splits,challenge=partition(rows)
        self.assertEqual(len(splits["test"]),30)
        self.assertTrue(all("-test-" in str(p) for p,_ in splits["test"]))
        self.assertEqual(len(challenge),1)
        train={str(p) for p,_ in splits["train"]}
        val={str(p) for p,_ in splits["validation"]}
        for cls in CLASSES:
            for i in range(0,50,2):
                self.assertEqual(f"{cls}-{i}.jpg" in train,f"{cls}-{i+1}.jpg" in train)
        self.assertFalse(train&val)
