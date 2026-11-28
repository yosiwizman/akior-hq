"""Synthetic-only tests. Do not publish fixture contracts as role source."""
import copy
import hashlib
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
import validate as v

ROOT=Path(__file__).resolve().parents[1]

class ValidationTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix="akior-validator-")
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        shutil.copytree(ROOT/"standards",self.root/"standards")
        for lane in v.COUNTS:
            (self.root/"source"/lane).mkdir(parents=True)
        self.roles=v.load_roster(self.root)

    def record(self,i):
        return {"id":i,"activation":["Synthetic test request"],"responsibilities":["Check fictional input"],"procedure":["Read fictional input","Return fictional output"],"inputs":["Fictional fixture"],"tools":["approved_files"],"deliverable":"Synthetic result","stop_conditions":["Missing scope"]}

    def write(self,i,data=None,lane=None):
        role=self.roles[i]
        p=self.root/"source"/(lane or role["lane"])/(i+".json")
        p.write_text(json.dumps(data if data is not None else self.record(i)),encoding="utf-8")
        return p

    def test_roster_and_partial(self):
        self.assertEqual(len(self.roles),145)
        self.assertEqual(v.check_source(self.root,self.roles),{})
        with self.assertRaises(v.Invalid): v.check_source(self.root,self.roles,complete=True)

    def test_complete_lane(self):
        for i,r in self.roles.items():
            if r["lane"]=="legal": self.write(i)
        self.assertEqual(len(v.check_source(self.root,self.roles,lane="legal")),10)
        with self.assertRaises(v.Invalid): v.check_source(self.root,self.roles,lane="executive")

    def test_missing_field(self):
        d=self.record("nado"); del d["deliverable"]; self.write("nado",d)
        with self.assertRaises(v.Invalid): v.check_source(self.root,self.roles)

    def test_extra_field(self):
        d=self.record("nado"); d["authority"]="approve"; self.write("nado",d)
        with self.assertRaises(v.Invalid): v.check_source(self.root,self.roles)

    def test_wrong_role(self):
        self.write("nado",self.record("lexo"))
        with self.assertRaises(v.Invalid): v.check_source(self.root,self.roles)

    def test_wrong_lane(self):
        self.write("nado",lane="business")
        with self.assertRaises(v.Invalid): v.check_source(self.root,self.roles)

    def test_forbidden_tool(self):
        d=self.record("nado"); d["tools"]=["terminal"]; self.write("nado",d)
        with self.assertRaises(v.Invalid): v.check_source(self.root,self.roles)

    def test_secret_like_fixture(self):
        d=self.record("nado"); d["deliverable"]="Synthetic "+"example"+"@"+"example.invalid"; self.write("nado",d)
        with self.assertRaises(v.Invalid): v.check_source(self.root,self.roles)

    def test_duplicate_json_key(self):
        p=self.write("nado"); p.write_text('{"id":"nado","id":"lexo"}',encoding="utf-8")
        with self.assertRaises(v.Invalid): v.read_json(p)

    def test_reporting_cycle(self):
        p=self.root/"standards/roster.json"; r=json.loads(p.read_text(encoding="utf-8"))
        r["roles"][0]["reports_to"]=r["roles"][0]["id"]; p.write_text(json.dumps(r),encoding="utf-8")
        with self.assertRaises(v.Invalid): v.load_roster(self.root)

    def test_scope(self):
        def git(*args):
            return subprocess.check_output(["git",*args],cwd=self.root,stderr=subprocess.DEVNULL).decode().strip()
        git("init","-b","main"); git("config","user.name","Synthetic"); git("config","user.email","fixture@example.invalid")
        git("add","."); git("commit","-m","base"); base=git("rev-parse","HEAD")
        self.write("nado"); git("add","."); git("commit","-m","role")
        self.assertEqual(v.check_scope(self.root,self.roles,base,"lane/legal"),"legal")
        with self.assertRaises(v.Invalid): v.check_scope(self.root,self.roles,base,"lane/business")
        (self.root/"standards/BASELINE.md").write_text("changed",encoding="utf-8"); git("add","."); git("commit","-m","out of scope")
        with self.assertRaises(v.Invalid): v.check_scope(self.root,self.roles,base,"lane/legal")

    def test_full_package_and_reproducibility(self):
        for i in self.roles: self.write(i)
        records=v.check_source(self.root,self.roles,complete=True)
        data=v.check_package(v.package_files(self.root,self.roles,records))
        self.assertEqual(len(data),15)
        v.build_package(self.root,".build-a",data); v.build_package(self.root,".build-b",data)
        self.assertEqual((self.root/".build-a/akior-hq.zip").read_bytes(),(self.root/".build-b/akior-hq.zip").read_bytes())
        shutil.copytree(self.root/".build-a/akior-hq",self.root/"distribution/akior-hq")
        v.verify_distribution(self.root,data)
        (self.root/"distribution/akior-hq/SKILL.md").write_text("tampered",encoding="utf-8")
        with self.assertRaises(v.Invalid): v.verify_distribution(self.root,data)
        bad=dict(data); bad["script.py"]=b"test"
        with self.assertRaises(v.Invalid): v.check_package(bad)
        bad=dict(data); bad["SKILL.md"]=b"[missing](missing.md)"
        with self.assertRaises(v.Invalid): v.check_package(bad)

if __name__=="__main__":
    unittest.main(verbosity=2)
