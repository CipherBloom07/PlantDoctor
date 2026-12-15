import os,unittest
from fastapi.testclient import TestClient
from .app import app
from .admin import create_account
from .staff_admin import create_staff
from .db import initialize,connect

@unittest.skipUnless(os.environ.get("MUNDAWISE_TEST_DISPOSABLE")=="YES","Disposable DB only")
class ReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not os.environ.get("MUNDAWISE_DATABASE_URL","").endswith("/mundawise_test"):raise RuntimeError("Disposable database required")
        initialize()
    def setUp(self):
        self.c=TestClient(app)
        self.a,self.at=create_staff("Fictional admin","admin")
        self.e,self.et=create_staff("Fictional expert","expert")
        _,self.ft=create_account("Fictional farmer")
    def h(self,t):return {"Authorization":"Bearer "+t}
    def draft(self):return {"problem_id":"maize_1","title":"Fictional educational draft","body":"Review example only.","source_url":"https://example.org/reference"}
    def create(self):return self.c.post("/v1/staff/reviews",headers=self.h(self.at),json=self.draft()).json()
    def test_roles_and_no_cross_access(self):
        self.assertEqual(self.c.get("/v1/staff/reviews",headers=self.h(self.ft)).status_code,401)
        self.assertEqual(self.c.get("/v1/sync/pull",headers=self.h(self.at)).status_code,401)
        self.assertEqual(self.c.post("/v1/staff/reviews",headers=self.h(self.et),json=self.draft()).status_code,403)
        row=self.create()
        self.assertNotIn(row["id"],[r["id"] for r in self.c.get("/v1/staff/reviews",headers=self.h(self.et)).json()["items"]])
        self.assertEqual(self.c.get("/v1/staff/reviews/"+row["id"]+"/audit",headers=self.h(self.et)).status_code,404)
    def test_review_workflow(self):
        row=self.create();url="/v1/staff/reviews/"+row["id"]
        self.assertEqual(self.c.post(url+"/decision",headers=self.h(self.et),json={"expected_revision":1,"decision":"reviewed","note":"Test"}).status_code,409)
        self.assertEqual(self.c.post(url+"/submit",headers=self.h(self.at),json={"expected_revision":1}).status_code,200)
        d={"expected_revision":2,"decision":"returned","note":"More evidence required"}
        self.assertEqual(self.c.post(url+"/decision",headers=self.h(self.at),json=d).status_code,403)
        self.assertEqual(self.c.post(url+"/decision",headers=self.h(self.et),json=d).status_code,200)
        self.assertEqual(self.c.put(url,headers=self.h(self.at),json={**self.draft(),"expected_revision":2}).status_code,409)
        self.assertEqual(self.c.put(url,headers=self.h(self.at),json={**self.draft(),"expected_revision":3}).status_code,200)
        self.assertEqual(self.c.post(url+"/submit",headers=self.h(self.at),json={"expected_revision":4}).status_code,200)
        out=self.c.post(url+"/decision",headers=self.h(self.et),json={"expected_revision":5,"decision":"reviewed","note":"Educational review only"})
        self.assertEqual(out.status_code,200)
        self.assertFalse(out.json()["publication_authorized"]);self.assertFalse(out.json()["treatment_authorized"])
        self.assertEqual(self.c.put(url,headers=self.h(self.at),json={**self.draft(),"expected_revision":6}).status_code,409)
        self.assertEqual([x["action"] for x in self.c.get(url+"/audit",headers=self.h(self.at)).json()["items"]],["created","submitted","returned","edited","submitted","reviewed"])
    def test_revoke_and_invalid_fields(self):
        self.assertEqual(self.c.post("/v1/staff/reviews",headers=self.h(self.at),json={**self.draft(),"publication_authorized":True}).status_code,422)
        with connect() as conn:conn.execute("UPDATE mw_staff SET active=false WHERE id=%s",(self.e,))
        self.assertEqual(self.c.get("/v1/staff/me",headers=self.h(self.et)).status_code,401)
    def test_portal_security_headers(self):
        r=self.c.get("/portal");self.assertEqual(r.status_code,200)
        self.assertIn("frame-ancestors 'none'",r.headers["content-security-policy"])
        self.assertEqual(r.headers["cache-control"],"no-store")
        self.assertEqual(self.c.get("/portal/app.js").status_code,200)
