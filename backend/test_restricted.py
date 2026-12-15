import os,secrets,unittest
from unittest.mock import patch
from uuid import uuid4
import psycopg
from psycopg import sql
from psycopg.conninfo import make_conninfo
from psycopg.types.json import Jsonb
from fastapi.testclient import TestClient
from .db import connect,initialize,initialize_restricted,connect_api
from .admin import create_account
from .staff_admin import create_staff
from .app import app

@unittest.skipUnless(os.environ.get("MUNDAWISE_TEST_DISPOSABLE")=="YES","Disposable DB only")
class RestrictedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not os.environ.get("MUNDAWISE_DATABASE_URL","").endswith("/mundawise_test"):raise RuntimeError("Dedicated disposable database required")
        initialize();initialize_restricted()
        cls.logins={}
        for scope in ("farm","staff"):
            name="mw_test_"+scope+"_"+uuid4().hex[:10]
            password=secrets.token_urlsafe(24)
            with connect() as conn:
                conn.execute(sql.SQL("CREATE ROLE {} LOGIN PASSWORD {} NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS").format(sql.Identifier(name),sql.Literal(password)))
                conn.execute(sql.SQL("GRANT {} TO {}").format(sql.Identifier("mw_"+scope+"_runtime"),sql.Identifier(name)))
            cls.logins[scope]=(name,make_conninfo(os.environ["MUNDAWISE_DATABASE_URL"],user=name,password=password))
        cls.env={"MUNDAWISE_FARM_DATABASE_URL":cls.logins["farm"][1],"MUNDAWISE_STAFF_DATABASE_URL":cls.logins["staff"][1],"MUNDAWISE_REQUIRE_RESTRICTED_DB":"YES"}
    @classmethod
    def tearDownClass(cls):
        with connect() as conn:
            for name,_ in cls.logins.values():conn.execute(sql.SQL("DROP ROLE {}").format(sql.Identifier(name)))
    def h(self,token):return {"Authorization":"Bearer "+token}
    def test_api_and_rls(self):
        a,ta=create_account("Fictional A");b,tb=create_account("Fictional B")
        _,admin=create_staff("Fictional admin","admin");_,expert=create_staff("Fictional expert","expert")
        def mutation():
            return {"mutation_id":str(uuid4()),"record_id":str(uuid4()),"kind":"farm","base_revision":0,"payload":{"name":"Fictional"}}
        m,n=mutation(),mutation()
        with patch.dict(os.environ,self.env):
            c=TestClient(app)
            self.assertEqual(c.get("/healthz").status_code,200)
            for token,body in ((ta,m),(tb,n)):
                r=c.post("/v1/sync/push",headers=self.h(token),json={"changes":[body]})
                self.assertEqual(r.status_code,200,r.text)
                r=c.get("/v1/sync/pull",headers=self.h(token))
                self.assertEqual(r.status_code,200,r.text)
                self.assertEqual([x["record_id"] for x in r.json()["changes"]],[body["record_id"]])
            with connect_api("farm") as conn:
                self.assertEqual(conn.execute("SELECT count(*) AS n FROM mw_records").fetchone()["n"],0)
                conn.execute("SELECT set_config('mundawise.owner_id',%s,true)",(str(a),))
                self.assertEqual(conn.execute("SELECT count(*) AS n FROM mw_records").fetchone()["n"],1)
                self.assertEqual(conn.execute("SELECT count(*) AS n FROM mw_records WHERE owner_id=%s",(b,)).fetchone()["n"],0)
            with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                with connect_api("farm") as conn:
                    conn.execute("SELECT set_config('mundawise.owner_id',%s,true)",(str(a),))
                    conn.execute("INSERT INTO mw_records(owner_id,kind,id,revision,payload) VALUES (%s,'farm',%s,1,%s)",(b,uuid4(),Jsonb({"name":"blocked"})))
            r=c.post("/v1/staff/reviews",headers=self.h(admin),json={"problem_id":"maize_1","title":"Fictional","body":"Example only","source_url":"https://example.org"})
            self.assertEqual(r.status_code,201,r.text);url="/v1/staff/reviews/"+r.json()["id"]
            self.assertEqual(c.post(url+"/submit",headers=self.h(admin),json={"expected_revision":1}).status_code,200)
            r=c.post(url+"/decision",headers=self.h(expert),json={"expected_revision":2,"decision":"reviewed","note":"Fictional review only"})
            self.assertEqual(r.status_code,200,r.text);self.assertFalse(r.json()["publication_authorized"])
            self.assertEqual(len(c.get(url+"/audit",headers=self.h(admin)).json()["items"]),3)
    def test_denied_sql(self):
        cases=[("farm","SELECT * FROM mw_staff"),("farm","UPDATE mw_accounts SET active=false"),
         ("farm","DELETE FROM mw_records"),("farm","DELETE FROM mw_receipts"),("staff","SELECT * FROM mw_records"),
         ("staff","UPDATE mw_staff SET role='admin'"),("staff","DELETE FROM mw_review_audit"),
         ("staff","UPDATE mw_review_audit SET action='changed'"),("staff","CREATE TABLE public.mw_unauthorized (id integer)")]
        with patch.dict(os.environ,self.env):
            for scope,query in cases:
                with self.subTest(query=query):
                    with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                        with connect_api(scope) as conn:conn.execute(query)
    def test_bad_configuration(self):
        for changes in ({"MUNDAWISE_STAFF_DATABASE_URL":""},{"MUNDAWISE_FARM_DATABASE_URL":self.env["MUNDAWISE_STAFF_DATABASE_URL"]},{"MUNDAWISE_FARM_DATABASE_URL":os.environ["MUNDAWISE_DATABASE_URL"]}):
            with patch.dict(os.environ,{**self.env,**changes}):
                with self.assertRaises(RuntimeError):connect_api("farm")
