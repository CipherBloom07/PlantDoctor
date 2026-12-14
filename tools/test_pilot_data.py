import tempfile
import unittest
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"ml"))
from pilot_data import prepare

class PilotDataTest(unittest.TestCase):
    def test_upstream_partitions_and_conflicts(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            for split in ("train","validation","test"):
                for label in ("healthy","bean_rust","angular_leaf_spot"):
                    folder=root/split/label;folder.mkdir(parents=True)
                    for i in range(21 if split=="train" else 6):
                        (folder/f"{i}.jpg").write_bytes(f"{split}/{label}/{i}".encode())
            (root/"train"/"healthy"/"duplicate.jpg").write_bytes(b"cross-split")
            (root/"test"/"bean_rust"/"duplicate.jpg").write_bytes(b"cross-split")
            (root/"train"/"healthy"/"same.jpg").write_bytes(b"train/healthy/0")
            rows,challenge,report=prepare(root)
            self.assertEqual(report["conflicting_duplicate_files_removed"],2)
            self.assertEqual(report["same_partition_duplicate_files_removed"],1)
            self.assertEqual(len(rows["train"]),42)
            self.assertEqual(len(rows["test"]),12)
            self.assertEqual(len(challenge),6)
            self.assertTrue(all(label in (0,1) for split in rows.values() for _,label in split))
