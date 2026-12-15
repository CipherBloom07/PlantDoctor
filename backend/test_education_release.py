import base64,json,os,unittest
from uuid import UUID
from fastapi.testclient import TestClient
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import rsa,padding
from cryptography.exceptions import InvalidSignature
from .app import app
from .db import initialize
from .staff_admin import create_staff
from .education_release import snapshot,encode_pack

@unittest.skipUnless(os.environ.get("MUNDAWISE_TEST_DISPOSABLE")=="YES","Disposable DB only")
class ReleaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not os.environ.get("MUNDAWISE_DATABASE_URL","").endswith("/mundawise_test"):raise RuntimeError("Disposable database required")
        initialize()
    def test_exact_review_and_signature(self):
        c=TestClient(app)
        _,a=create_staff("Fictional admin","admin");_,e=create_staff("Fictional reviewer","expert")
        ah={"Authorization":"Bearer "+a};eh={"Authorization":"Bearer "+e}
        row=c.post("/v1/staff/reviews",headers=ah,json={"problem_id":"maize_1","title":"Fictional","body":"Example only","source_url":"https://example.org"}).json()
        rid=UUID(row["id"]);url="/v1/staff/reviews/"+str(rid)
        with self.assertRaises(ValueError):snapshot([(rid,1)],1)
        self.assertEqual(c.post(url+"/submit",headers=ah,json={"expected_revision":1}).status_code,200)
        self.assertEqual(c.post(url+"/decision",headers=eh,json={"expected_revision":2,"decision":"reviewed","note":"Fictional review"}).status_code,200)
        with self.assertRaises(ValueError):snapshot([(rid,2)],1)
        p=snapshot([(rid,3)],1)
        self.assertFalse(p["treatment_authorized"]);self.assertFalse(p["diagnosis_authorized"])
        with self.assertRaises(ValueError):snapshot([(rid,3),(rid,3)],1)
        k=rsa.generate_private_key(public_exponent=65537,key_size=3072)
        pack=encode_pack(p,k);data=base64.b64decode(pack["payload"]);sig=base64.b64decode(pack["signature"])
        self.assertEqual(json.loads(data),p)
        k.public_key().verify(sig,data,padding.PKCS1v15(),hashes.SHA256())
        with self.assertRaises(InvalidSignature):k.public_key().verify(sig,data+b" ",padding.PKCS1v15(),hashes.SHA256())
