import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"ml"))
from reliability_policy import decisions,metrics,select

class ReliabilityPolicyTest(unittest.TestCase):
    def test_known_exclusions_and_uncertainty(self):
        scores=[[.95,.02,.02,.01],[.05,.90,.03,.02],[.01,.01,.97,.01],
                [.01,.01,.01,.97],[.49,.48,.02,.01]]
        policy={"enabled":True,"confidence":.8,"margin":.2}
        self.assertEqual(decisions(scores,policy),[0,1,-1,-1,-1])
        m=metrics(scores,[0,1,2,3,0],policy)
        self.assertEqual(m["angular_leaf_spot_false_acceptance"]["accepted"],0)
        self.assertEqual(m["supported_coverage"],2/3)
    def test_policy_fails_closed_when_classes_missing(self):
        p=select([[.99,.005,.003,.002]],[0])
        self.assertFalse(p["enabled"])
        self.assertEqual(decisions([[.99,.005,.003,.002]],p),[-1])
    def test_validation_can_find_policy(self):
        scores=[[.98,.01,.005,.005],[.01,.98,.005,.005],
                [.005,.005,.98,.01],[.005,.005,.01,.98]]
        p=select(scores,[0,1,2,3])
        self.assertTrue(p["enabled"])
        self.assertEqual(decisions(scores,p),[0,1,-1,-1])
    def test_invalid_scores(self):
        with self.assertRaises(ValueError):
            decisions([[1,1,0,0]],{"enabled":True,"confidence":.8,"margin":.2})
