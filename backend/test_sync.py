"""Disposable PostgreSQL integration tests; never run against a real farm database."""
import os
import unittest
from uuid import uuid4
from concurrent.futures import ThreadPoolExecutor
from fastapi.testclient import TestClient
from .admin import create_account
from .db import initialize,connect
from .app import app
def mutation(kind,rid,payload,rev=0):
    return {"mutation_id":str(uuid4()),"kind":kind,"record_id":str(rid),"base_revision":rev,"payload":payload}
@unittest.skipUnless(os.environ.get("MUNDAWISE_TEST_DISPOSABLE")=="YES","Disposable DB opt-in required")
class SyncTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not os.environ.get("MUNDAWISE_DATABASE_URL","").endswith("/mundawise_test"):
            raise RuntimeError("Tests require dedicated mundawise_test database")
        initialize()
    def setUp(self):
        self.client=TestClient(app)
        self.a,self.ta=create_account("Fictional A")
        self.b,self.tb=create_account("Fictional B")
    def headers(self,token):return {"Authorization":"Bearer "+token}
    def push(self,token,*changes):return self.client.post("/v1/sync/push",headers=self.headers(token),json={"changes":list(changes)})
    def pull(self,token,after=0,limit=50):return self.client.get(f"/v1/sync/pull?after={after}&limit={limit}",headers=self.headers(token))
    def test_auth_revocation_and_isolation(self):
        self.assertEqual(self.client.get("/v1/sync/pull").status_code,401)
        fid=uuid4();m=mutation("farm",fid,{"name":"A"})
        self.assertEqual(self.push(self.ta,m).status_code,200)
        self.assertEqual(self.pull(self.tb).json()["changes"],[])
        self.assertEqual(self.push(self.tb,mutation("field",uuid4(),{"name":"Wrong owner","farm_id":str(fid)})).status_code,409)
        self.assertEqual(self.push(self.tb,mutation("farm",fid,{"name":"B"},1)).status_code,409)
        with connect() as conn:conn.execute("UPDATE mw_accounts SET active=false WHERE id=%s",(self.a,))
        self.assertEqual(self.pull(self.ta).status_code,401)
    def test_idempotency_conflict_and_pagination(self):
        fid=uuid4();m=mutation("farm",fid,{"name":"A"})
        first=self.push(self.ta,m);self.assertEqual(first.status_code,200)
        self.assertEqual(first.json(),self.push(self.ta,m).json())
        altered=dict(m,payload={"name":"Changed"})
        self.assertEqual(self.push(self.ta,altered).status_code,409)
        self.assertEqual(self.push(self.ta,mutation("farm",fid,{"name":"Stale"})).status_code,409)
        self.assertEqual(self.push(self.ta,mutation("farm",fid,{"name":"Updated"},1)).status_code,200)
        page=self.pull(self.ta,limit=1).json()
        self.assertTrue(page["has_more"]);self.assertEqual(page["next_cursor"],1)
        nxt=self.pull(self.ta,after=1).json()
        self.assertEqual(nxt["changes"][0]["payload"]["name"],"Updated")
        self.assertFalse(nxt["has_more"])
        self.assertEqual(self.pull(self.ta,after=99).status_code,409)
    def test_atomic_batch_and_parent_order(self):
        fid,field,act=uuid4(),uuid4(),uuid4()
        farm=mutation("farm",fid,{"name":"Farm"})
        wrong=mutation("field",field,{"name":"Field","farm_id":str(uuid4())})
        self.assertEqual(self.push(self.ta,farm,wrong).status_code,409)
        self.assertEqual(self.pull(self.ta).json()["changes"],[])
        fld=mutation("field",field,{"name":"Field","farm_id":str(fid),"area_ha":2.5})
        activity=mutation("activity",act,{"field_id":str(field),"activity_kind":"planting","crop_id":"maize","event_date":"2024-01-01"})
        self.assertEqual(self.push(self.ta,farm,fld,activity).status_code,200)
        self.assertEqual(self.push(self.ta,mutation("activity",act,activity["payload"],1)).status_code,409)
        self.assertEqual(len(self.pull(self.ta).json()["changes"]),3)
    def test_invalid_and_oversize(self):
        m=mutation("farm",uuid4(),{"name":"Farm","owner_id":str(self.b)})
        self.assertEqual(self.push(self.ta,m).status_code,422)
        m=mutation("field",uuid4(),{"name":"Field","farm_id":str(uuid4()),"area_ha":-1})
        self.assertEqual(self.push(self.ta,m).status_code,422)
        self.assertEqual(self.client.post("/v1/sync/push",headers=self.headers(self.ta),content=b"x"*300000).status_code,413)
    def test_concurrent_revision_conflict(self):
        fid=uuid4()
        self.assertEqual(self.push(self.ta,mutation("farm",fid,{"name":"Original"})).status_code,200)
        requests=[mutation("farm",fid,{"name":f"Edit {n}"},1) for n in range(2)]
        with ThreadPoolExecutor(max_workers=2) as pool:
            statuses=sorted(pool.map(lambda m:self.push(self.ta,m).status_code,requests))
        self.assertEqual(statuses,[200,409])
        self.assertEqual([c["cursor"] for c in self.pull(self.ta).json()["changes"]],[1,2])
