import json,subprocess,sys,tempfile,unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]

class GenericPracticeAuditTest(unittest.TestCase):
    def run_cli(self, script, payloads, extra=()):
        with tempfile.TemporaryDirectory() as d:
            ins=[]
            for i,p in enumerate(payloads):
                ip=Path(d)/f"in{i}.json";ip.write_text(json.dumps({"value":p}),encoding="utf-8");ins.append(str(ip))
            op=Path(d)/"out.json"
            r=subprocess.run([sys.executable,str(ROOT/"scripts/audit"/script),*ins,str(op),*extra],capture_output=True,text=True)
            return r.returncode,json.loads(op.read_text(encoding="utf-8"))

    def test_same_net_via_tiers_and_inside_waiver(self):
        snap={"components":{"U1":{"pads":[{"n":"1","net":"GND","layer":1,"bbox":[0,0,1,1]}]}}}
        geo={"vias":[
            {"net":"GND","x":1.25,"y":0.5,"dia":0.5,"hole":0.3},   # outside tangent
            {"net":"GND","x":1.20,"y":0.5,"dia":0.5,"hole":0.3},   # edge overlap 0.05
            {"net":"GND","x":0.50,"y":0.5,"dia":0.5,"hole":0.3},   # inside pad
            {"net":"OTHER","x":0.2,"y":0.2,"dia":0.5,"hole":0.3},  # ignored
        ]}
        rc,o=self.run_cli("pcb-gnd-via-placement-audit.py",[geo,snap],["--net","GND"])
        self.assertEqual(rc,1);self.assertEqual([v["best"] for v in o["vias"]],["TANGENT","EDGE_OVERLAP","INSIDE_PAD"])
        self.assertIn("VIA_INSIDE_PAD_NEEDS_WAIVER",[e["code"] for e in o["errors"]])
        rc,o=self.run_cli("pcb-gnd-via-placement-audit.py",[geo,snap],["--net","GND","--allow-inside","U1.1"])
        self.assertEqual(rc,0);self.assertEqual(o["errors"],[])
        self.assertTrue(any(i["code"]=="VIA_INSIDE_PAD_WAIVED" for i in o["infos"]))
        self.assertIn("not via-in-pad process approval",o["process_caveat"])

    def test_via_audit_net_is_parameterized(self):
        snap={"components":{"C1":{"pads":[{"n":"2","net":"AGND","layer":1,"bbox":[0,0,1,1]}]}}}
        geo={"vias":[{"net":"AGND","x":1.25,"y":0.5,"dia":0.5,"hole":0.3}]}
        rc,o=self.run_cli("pcb-gnd-via-placement-audit.py",[geo,snap],["--net","AGND"])
        self.assertEqual(rc,0);self.assertEqual(o["net"],"AGND");self.assertEqual(o["vias"][0]["best"],"TANGENT")

    def test_every_component_needs_visible_reference(self):
        snap={"components":{
            "A":{"x":1,"y":1,"pads":[]},"B":{"x":2,"y":1,"pads":[]}
        },"strings":[{"layer":3,"text":"A","x":1,"y":1,"fontSize":.5,"visible":True}]}
        rc,o=self.run_cli("pcb-reference-silk-audit.py",[snap],["--min-mm",".45"])
        self.assertEqual(rc,1);self.assertIn("REF_SILK_MISSING",[e["code"] for e in o["errors"]])
        snap["strings"].append({"layer":4,"text":"B","x":2,"y":1,"fontSize":.3,"visible":True})
        rc,o=self.run_cli("pcb-reference-silk-audit.py",[snap],["--min-mm",".45"])
        self.assertEqual(rc,1);self.assertIn("REF_SILK_TOO_SMALL",[e["code"] for e in o["errors"]])
        # A hidden designator is allowed only as an explicit documented compensation waiver warning.
        snap["strings"]=[{"layer":3,"text":"A","x":1,"y":1,"fontSize":.5,"visible":True}]
        rc,o=self.run_cli("pcb-reference-silk-audit.py",[snap],["--min-mm",".45","--allow-hidden","B"])
        self.assertEqual(rc,0);self.assertEqual(o["hidden_waived"],1);self.assertIn("REF_SILK_HIDDEN_WITH_COMPENSATION_WAIVER",[w["code"] for w in o["warnings"]])

if __name__=="__main__":
    unittest.main()
