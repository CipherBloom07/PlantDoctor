import unittest
from fastapi.testclient import TestClient
from .app import app
class SecurityTests(unittest.TestCase):
    def test_validation_no_input_echo(self):
        c=TestClient(app)
        token="mw_"+"a"*43
        marker="PRIVATE_TEST_MARKER"
        r=c.post("/v1/sync/push",headers={"Authorization":"Bearer "+token},json={"changes":[],"invalid":marker})
        self.assertEqual(r.status_code,422)
        self.assertNotIn(marker,r.text);self.assertNotIn(token,r.text)
        self.assertEqual(r.headers["cache-control"],"no-store")
        self.assertEqual(r.headers["x-content-type-options"],"nosniff")
        self.assertEqual(r.headers["x-frame-options"],"DENY")
    def test_unauthenticated(self):
        r=TestClient(app).get("/v1/staff/reviews")
        self.assertEqual(r.status_code,401)
        self.assertEqual(r.headers["cache-control"],"no-store")
