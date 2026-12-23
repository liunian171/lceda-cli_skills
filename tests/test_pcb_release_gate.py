import json,subprocess,sys,tempfile,unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/"scripts/audit/pcb-release-gate.py"
SMOKE_GEO=ROOT/"examples/pcb-routing/smoke-geometry.json"
SMOKE_POLICY=ROOT/"examples/pcb-routing/smoke-policy.yaml"


class ReleaseGateTest(unittest.TestCase):
    def run_gate(self, geo_path, out_path):
        return subprocess.run([sys.executable,str(SCRIPT),"--geometry",str(geo_path),"--policy",str(SMOKE_POLICY),"--out",str(out_path)],capture_output=True,text=True)

    def test_smoke_geometry_passes_both_policy_and_geometry(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/"gate.json"
            r=self.run_gate(SMOKE_GEO,out)
            g=json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(r.returncode,0);self.assertTrue(g["ok"]);self.assertEqual(g["failedChecks"],[])
            self.assertEqual({c["name"] for c in g["checks"]},{"policy","geometry"})

    def test_policy_pass_but_hard_corner_makes_gate_fail(self):
        g=json.loads(SMOKE_GEO.read_text(encoding="utf-8"))
        # Two lines meet at a degree-2 same-net/layer node at 90 degrees; native DRC field remains passed.
        g["lines"] += [
            {"id":"l3","net":"SIG","layer":1,"x1":0,"y1":0,"x2":1,"y2":0,"w":0.254},
            {"id":"l4","net":"SIG","layer":1,"x1":1,"y1":0,"x2":1,"y2":1,"w":0.254},
        ]
        with tempfile.TemporaryDirectory() as d:
            gp=Path(d)/"bad.json";gp.write_text(json.dumps(g),encoding="utf-8");out=Path(d)/"gate.json"
            r=self.run_gate(gp,out);res=json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(r.returncode,1);self.assertFalse(res["ok"]);self.assertEqual(res["failedChecks"],["geometry"])
            self.assertTrue(any(c["name"]=="policy" and c["ok"] for c in res["checks"]))
            audit=json.loads((Path(d)/"gate.geometry.json").read_text(encoding="utf-8"))
            self.assertTrue(any(e["code"]=="ROUTE_SHARP_LINE_CORNER" for e in audit["errors"]))

if __name__=="__main__":
    unittest.main()
