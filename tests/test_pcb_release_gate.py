import json,subprocess,sys,tempfile,unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/"scripts/audit/pcb-release-gate.py"
SMOKE_GEO=ROOT/"examples/pcb-routing/smoke-geometry.json"
SMOKE_POLICY=ROOT/"examples/pcb-routing/smoke-policy.yaml"


class ReleaseGateTest(unittest.TestCase):
    def run_gate(self, geo_path, out_path, *extra):
        return subprocess.run([sys.executable,str(SCRIPT),"--geometry",str(geo_path),"--policy",str(SMOKE_POLICY),"--out",str(out_path),*extra],capture_output=True,text=True)

    def test_smoke_partial_is_explicit_and_never_release_ready(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/"gate.json"
            r=self.run_gate(SMOKE_GEO,out,"--allow-partial")
            g=json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(r.returncode,0);self.assertTrue(g["ok"]);self.assertEqual(g["verdict"],"PARTIAL")
            self.assertFalse(g["releaseReady"]);self.assertEqual(g["failedChecks"],[])
            self.assertEqual(g["snapshotChecks"],"NOT_CHECKED_PARTIAL_ALLOWED")
            self.assertEqual(set(g["missingChecks"]),{"viaPlacement","referenceSilk","padAxisAdvisory"})
            self.assertEqual({c["name"] for c in g["checks"]},{"policy","geometry"})

    def test_missing_snapshot_without_partial_is_hard_fail(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/"gate.json"
            r=self.run_gate(SMOKE_GEO,out)
            g=json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(r.returncode,1);self.assertFalse(g["ok"]);self.assertEqual(g["verdict"],"FAIL")
            self.assertFalse(g["releaseReady"]);self.assertIn("snapshotChecks",g["failedChecks"])
            self.assertEqual(g["snapshotChecks"],"NOT_CHECKED")
            self.assertTrue(any(c["name"]=="snapshotChecks" and c["ok"] is False for c in g["checks"]))
            self.assertIn("referenceSilk",g["missingChecks"])

    def test_policy_pass_but_hard_corner_makes_partial_gate_fail(self):
        g=json.loads(SMOKE_GEO.read_text(encoding="utf-8"))
        g["lines"] += [
            {"id":"l3","net":"SIG","layer":1,"x1":0,"y1":0,"x2":1,"y2":0,"w":0.254},
            {"id":"l4","net":"SIG","layer":1,"x1":1,"y1":0,"x2":1,"y2":1,"w":0.254},
        ]
        with tempfile.TemporaryDirectory() as d:
            gp=Path(d)/"bad.json";gp.write_text(json.dumps(g),encoding="utf-8");out=Path(d)/"gate.json"
            r=self.run_gate(gp,out,"--allow-partial");res=json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(r.returncode,1);self.assertFalse(res["ok"]);self.assertEqual(res["failedChecks"],["geometry"])
            self.assertFalse(res["releaseReady"]);self.assertEqual(res["verdict"],"FAIL")
            self.assertTrue(any(c["name"]=="policy" and c["ok"] for c in res["checks"]))
            audit=json.loads((Path(d)/"gate.geometry.json").read_text(encoding="utf-8"))
            self.assertTrue(any(e["code"]=="ROUTE_SHARP_LINE_CORNER" for e in audit["errors"]))

    def test_full_snapshot_path_can_return_release_pass(self):
        # Tiny synthetic fixture: geometry fixture has one U1 component; snapshot supplies U1 silk label and a GND pad for via audit.
        snap={"components":{"U1":{"x":1.0,"y":1.0,"rotation":0,"pads":[{"n":"1","net":"GND","layer":1,"bbox":[0.5,0.5,1.5,1.5]}]}},
              "strings":[{"id":"s1","layer":3,"text":"U1","x":1.0,"y":1.0,"fontSize":0.8,"alignMode":5,"rotation":0,"visible":True}]}
        with tempfile.TemporaryDirectory() as d:
            sp=Path(d)/"snap.json";sp.write_text(json.dumps(snap),encoding="utf-8");out=Path(d)/"gate.json"
            r=self.run_gate(SMOKE_GEO,out,"--snapshot",str(sp))
            g=json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(g["snapshotChecks"],"RAN")
            if r.returncode!=0: print('FULL_SNAPSHOT_GATE_FAILED',json.dumps(g,ensure_ascii=False)[:2000])
            self.assertEqual(r.returncode,0);self.assertTrue(g["ok"]);self.assertEqual(g["verdict"],"PASS");self.assertTrue(g["releaseReady"]);self.assertEqual(g["failedChecks"],[])
            self.assertEqual({c["name"] for c in g["checks"]},{"policy","geometry","viaPlacement","referenceSilk","padAxisAdvisory"})

if __name__=="__main__":
    unittest.main()
