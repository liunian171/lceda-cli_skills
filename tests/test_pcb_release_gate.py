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
            self.assertEqual(set(g["missingChecks"]),{"viaPlacement","referenceSilk","padAxisAdvisory","layoutQualityChecks"})
            self.assertEqual(g["layoutQualityChecks"],"NOT_CHECKED")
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

    def test_snapshot_without_layout_spec_fails_closed(self):
        snap={"components":{"U1":{"x":1.0,"y":1.0,"rotation":0,"pads":[{"n":"1","net":"","layer":1,"bbox":[0.5,0.5,1.5,1.5]}]}},
              "strings":[{"id":"s1","layer":3,"text":"U1","x":1.0,"y":2.5,"fontSize":0.8,"alignMode":5,"rotation":0,"visible":True}]}
        with tempfile.TemporaryDirectory() as d:
            sp=Path(d)/"snap.json";sp.write_text(json.dumps(snap),encoding="utf-8");out=Path(d)/"gate.json"
            r=self.run_gate(SMOKE_GEO,out,"--snapshot",str(sp))
            g=json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(g["snapshotChecks"],"RAN");self.assertEqual(g["layoutQualityChecks"],"NOT_CHECKED")
            self.assertEqual(r.returncode,1);self.assertFalse(g["ok"]);self.assertEqual(g["verdict"],"FAIL");self.assertFalse(g["releaseReady"])
            self.assertIn("layoutQualityChecks",g["failedChecks"])

    def test_snapshot_plus_layout_quality_can_return_full_release_pass(self):
        # Synthetic smoke fixture: minimal snapshot, layout spec, placement plan and empty footprint report.
        snap={"components":{"U1":{"x":1.0,"y":1.0,"rotation":0,"pads":[{"n":"1","net":"","layer":1,"bbox":[0.5,0.5,1.5,1.5]}]}},
              "strings":[{"id":"s1","layer":3,"text":"U1","x":1.0,"y":2.5,"fontSize":0.8,"alignMode":5,"rotation":0,"visible":True}]}
        spec={"silk":{"minFontMm":0.5,"refMaxDistanceMm":3.0}}
        plan={"board":{"width":2.0,"height":4.0},"holes":[],"components":[{"ref":"U1"}]}
        fpr={"thresholds":{"min_clearance_mm":0.15,"green_clearance_mm":0.2},"cross_component_silk_pad":{"pairs_below_green":[]},"cross_component_silk_silk":{"owner_pairs":[]}}
        with tempfile.TemporaryDirectory() as d:
            d=Path(d); sp=d/"snap.json"; sp.write_text(json.dumps(snap),encoding="utf-8")
            qp=d/"spec.yaml"; qp.write_text(json.dumps(spec),encoding="utf-8")
            pp=d/"plan.json"; pp.write_text(json.dumps(plan),encoding="utf-8")
            fp=d/"fp.json"; fp.write_text(json.dumps(fpr),encoding="utf-8")
            out=d/"gate.json"
            r=self.run_gate(SMOKE_GEO,out,"--snapshot",str(sp),"--layout-spec",str(qp),"--placement-plan",str(pp),"--footprint-silk-report",str(fp))
            g=json.loads(out.read_text(encoding="utf-8"))
            if r.returncode!=0: print("FULL_GATE_FAILED",json.dumps(g,ensure_ascii=False)[:3000])
            self.assertEqual(r.returncode,0);self.assertTrue(g["ok"]);self.assertEqual(g["verdict"],"PASS");self.assertTrue(g["releaseReady"]);self.assertEqual(g["failedChecks"],[])
            self.assertEqual(g["snapshotChecks"],"RAN");self.assertEqual(g["layoutQualityChecks"],"RAN")
            self.assertEqual({c["name"] for c in g["checks"]},{"policy","geometry","viaPlacement","referenceSilk","padAxisAdvisory","layoutQualityChecks"})

if __name__=="__main__":
    unittest.main()
