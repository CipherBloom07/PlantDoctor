"""Run the exact Room migration SQL in SQLite and test preservation/referential integrity.
This complements, but does not replace, an instrumented Android Room migration test."""
import re
import sqlite3
import unittest
from pathlib import Path
class FarmMigrationTests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(":memory:")
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.execute("CREATE TABLE observations (id INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL,crop TEXT NOT NULL,signs TEXT NOT NULL,createdAt INTEGER NOT NULL)")
        self.db.execute("INSERT INTO observations(crop,signs,createdAt) VALUES ('Maize','Old observation',123)")
        source=(Path(__file__).resolve().parents[1]/"app/src/main/java/zw/farmhandy/plantdoctor/data/FarmRecords.kt").read_text()
        statements=re.findall(r'db\.execSQL\("([^"]+)"\)',source)
        self.assertEqual(len(statements),7)
        for sql in statements:self.db.execute(sql)
    def tearDown(self):self.db.close()
    def test_preserves_observations(self):
        self.assertEqual(self.db.execute("SELECT id,crop,signs,createdAt,fieldId FROM observations").fetchall(),[(1,"Maize","Old observation",123,None)])
    def test_relationships(self):
        self.db.execute("INSERT INTO farms VALUES ('f','Farm','',1,1)")
        self.db.execute("INSERT INTO farm_fields VALUES ('field','f','A',2.5,1,1)")
        self.db.execute("INSERT INTO farm_activities VALUES ('a','field','planting','maize','2026-12-01','',1,1)")
        self.db.execute("UPDATE observations SET fieldId='field' WHERE id=1")
        with self.assertRaises(sqlite3.IntegrityError):self.db.execute("DELETE FROM farms WHERE id='f'")
        with self.assertRaises(sqlite3.IntegrityError):self.db.execute("DELETE FROM farm_fields WHERE id='field'")
        with self.assertRaises(sqlite3.IntegrityError):self.db.execute("UPDATE observations SET fieldId='missing' WHERE id=1")
        self.db.execute("DELETE FROM farm_activities WHERE id='a'")
        self.db.execute("DELETE FROM farm_fields WHERE id='field'")
        self.assertIsNone(self.db.execute("SELECT fieldId FROM observations WHERE id=1").fetchone()[0])
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM observations").fetchone()[0],1)
