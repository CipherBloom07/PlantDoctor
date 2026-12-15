import os,unittest
from unittest.mock import patch
from .db import hosted_connection_params,connect_api
class HostedTests(unittest.TestCase):
    def test_secure_dsn(self):
        d="postgresql://user:fake@db.example.org:5432/db?sslmode=verify-full"
        self.assertEqual(hosted_connection_params(d)["host"],"db.example.org")
        for bad in (d.replace("verify-full","require"),d.replace("verify-full","disable"),d.replace("user:fake","user"),d+"&options=-c%20search_path%3Dother"):
            with self.assertRaises(RuntimeError):hosted_connection_params(bad)
    def test_hosted_fail_closed(self):
        with patch.dict(os.environ,{"MUNDAWISE_REQUIRE_RESTRICTED_DB":"YES","MUNDAWISE_HOSTED":"YES","MUNDAWISE_FARM_DATABASE_URL":"","MUNDAWISE_STAFF_DATABASE_URL":""}):
            with self.assertRaises(RuntimeError):connect_api("farm")
        with patch.dict(os.environ,{"MUNDAWISE_REQUIRE_RESTRICTED_DB":"YES","MUNDAWISE_HOSTED":"YES","MUNDAWISE_FARM_DATABASE_URL":"postgresql://u:p@example.org/db?sslmode=require","MUNDAWISE_STAFF_DATABASE_URL":"postgresql://u:p@example.org/db?sslmode=require"}):
            with self.assertRaises(RuntimeError):connect_api("farm")
