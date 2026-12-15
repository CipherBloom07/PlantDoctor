import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"ml"))
from selective_policy import summarize,select
class SelectiveTests(unittest.TestCase):
    def test_good_validation(self):
        scores=[];truth=[];groups=[]
        for i in range(4):
            row=[.01]*4;row[i]=.97
            scores.extend([row]*30);truth.extend([i]*30);groups.extend([str(i)]*30)
        p=select(scores,truth,groups,3)
        self.assertTrue(p["enabled"])
        self.assertEqual(summarize(scores,truth,groups,3,p)["accepted"],90)
    def test_high_confidence_wrong_healthy_disables(self):
        scores=[[.97,.01,.01,.01]]*30+[[.01,.97,.01,.01]]*30+[[.01,.01,.97,.01]]*30+[[.97,.01,.01,.01]]*30
        truth=[0]*30+[1]*30+[2]*30+[3]*30;groups=list(map(str,truth))
        p=select(scores,truth,groups,3)
        self.assertFalse(p["enabled"])
        self.assertEqual(summarize(scores,truth,groups,3,p)["accepted"],0)
    def test_unseen_and_invalid(self):
        p={"enabled":True,"confidence":.8,"margin":.2}
        m=summarize([[.97,.01,.01,.01]],[-1],["unseen"],3,p)
        self.assertEqual(m["negative_groups"]["unseen"]["coverage"],1)
        self.assertEqual(m["diseased_called_healthy"],1)
        with self.assertRaises(ValueError):summarize([[float("nan"),0,0,0]],[0],["healthy"],3,p)
