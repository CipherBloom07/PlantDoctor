import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"ml"))
from tomato_reliability import CLASSES,UNSEEN,partition,coverage_by_source

def fixture():
    rows=[]
    for cls in CLASSES:
        for split,ng in (("train",20),("test",5)):
            for g in range(ng):
                for i in range(5):
                    key=f"{cls}/{split}/{g}/{i}"
                    rows.append(dict(path=key,file=Path(key),group=f"{cls}/{split}/{g}",class_=cls,original_split=split))
    cls=sorted(UNSEEN)[0]
    for i in range(25):
        key=f"{cls}/test/{i}"
        rows.append(dict(path=key,file=Path(key),group=key,class_=cls,original_split="test"))
    for row in rows:row["class"]=row.pop("class_")
    return rows

class TomatoReliabilityPartitionTests(unittest.TestCase):
    def test_proxy_and_floors(self):
        rows=fixture()
        self.assertNotIn("Corn_(maize)___healthy",CLASSES)
        splits,groups,unseen=partition(rows)
        for cls in CLASSES:
            for split in splits:self.assertGreaterEqual(groups[split].count(cls),20)
        self.assertEqual(len(unseen),25)
        self.assertEqual(coverage_by_source(rows)["Potato___healthy"]["train"]["leaf_groups"],20)
        self.assertTrue(all(y in range(7) for rs in splits.values() for _,y in rs))
    def test_no_lowering_floors(self):
        rows=[r for r in fixture() if r["class"]!="Potato___healthy"]
        with self.assertRaisesRegex(ValueError,"Potato___healthy"):partition(rows)
    def test_unseen_floor_and_no_training(self):
        rows=[r for r in fixture() if r["class"] not in UNSEEN]
        with self.assertRaisesRegex(ValueError,"No unseen disease challenge"):partition(rows)
        self.assertEqual(partition(rows,allow_missing_unseen=True)[2],[])
        rows=fixture()
        next(r for r in rows if r["class"] in UNSEEN)["original_split"]="train"
        with self.assertRaisesRegex(ValueError,"Unseen class leaked"):partition(rows)
