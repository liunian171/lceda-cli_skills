"""L-120 offline routing geometry assertions (no EDA)."""
import json, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/audit/pcb-route-geometry-audit.py"
PLAN = ROOT / "design/esp32c3-pcb-final/layer-plan-L120.json"
ACTUAL = ROOT / "design/esp32c3-pcb-final/post-route-L120-geom2.json"


class TestRouteGeometryAudit(unittest.TestCase):
    def run_audit(self, geo, plan=False):
        with tempfile.TemporaryDirectory() as d:
            gi, go = Path(d) / "geo.json", Path(d) / "out.json"
            gi.write_text(json.dumps(geo), encoding="utf-8")
            cmd = [sys.executable, str(SCRIPT), str(gi), str(go)]
            if plan: cmd += ["--plan", str(PLAN)]
            p = subprocess.run(cmd, capture_output=True, text=True)
            self.assertTrue(go.exists(), p.stderr)
            return json.loads(go.read_text(encoding="utf-8"))

    def test_actual_first_batch_rounded_tracks_pass(self):
        geo = json.loads(ACTUAL.read_text(encoding="utf-8"))["value"]
        r = self.run_audit(geo, plan=True)
        self.assertTrue(r["ok"], r["errors"])
        self.assertEqual(r["counts"], {"lines": 8, "arcs": 6, "vias": 0, "errors": 0, "warnings": 0})
        self.assertEqual(r["plan"]["used_by_layer"], {"1": ["USB_DM", "USB_DP"]})
        self.assertEqual(r["plan"]["via_count"], {})
        lengths = r["geometry_summary"]["length_mm_by_net"]
        self.assertLess(abs(lengths["USB_DP"] - lengths["USB_DM"]), 0.254)
        self.assertGreater(lengths["USB_DP"], 3.8)
        self.assertGreater(lengths["USB_DM"], 3.6)

    def test_sharp_line_only_right_angle_is_error(self):
        geo = {"lines": [
            {"id": "a", "net": "N", "layer": 1, "x1": 0, "y1": 0, "x2": 1, "y2": 0, "w": .2},
            {"id": "b", "net": "N", "layer": 1, "x1": 1, "y1": 0, "x2": 1, "y2": 1, "w": .2},
        ], "arcs": [], "vias": []}
        r = self.run_audit(geo)
        self.assertFalse(r["ok"])
        self.assertEqual([e["code"] for e in r["errors"]], ["ROUTE_SHARP_LINE_CORNER"])
        self.assertAlmostEqual(r["errors"][0]["detail"]["turnDeg"], 90.0)

    def test_45_degree_chamfer_is_allowed(self):
        geo = {"lines": [
            {"id": "a", "net": "N", "layer": 1, "x1": 0, "y1": 0, "x2": 1, "y2": 0, "w": .2},
            {"id": "b", "net": "N", "layer": 1, "x1": 1, "y1": 0, "x2": 1.4, "y2": .4, "w": .2},
            {"id": "c", "net": "N", "layer": 1, "x1": 1.4, "y1": .4, "x2": 1.4, "y2": 1.4, "w": .2},
        ], "arcs": [], "vias": []}
        r = self.run_audit(geo)
        self.assertTrue(r["ok"], r["errors"])
        self.assertEqual(r["counts"]["lines"], 3)

    def test_small_arc_radius_rejected_and_arc_tangency_checked(self):
        # Chord 0.2mm over +90deg => radius 0.1414mm, below 0.149 quantization-aware floor.
        small = {"lines": [], "arcs": [{"id": "r", "net": "N", "layer": 1, "x1": 0, "y1": 0, "x2": .2, "y2": 0, "angle": 90, "w": .2}], "vias": []}
        r = self.run_audit(small)
        self.assertIn("ROUTE_ARC_RADIUS_OUT_OF_RANGE", [e["code"] for e in r["errors"]])
        # r=.2mm +90 arc from (1,1) to (1.2,1.2) starts tangent east; a vertical line leaving the start is 90deg off.
        bad = {"lines": [{"id": "l", "net": "N", "layer": 1, "x1": 1, "y1": 1, "x2": 1, "y2": .5, "w": .2}], "arcs": [{"id": "a", "net": "N", "layer": 1, "x1": 1, "y1": 1, "x2": 1.2, "y2": 1.2, "angle": 90, "w": .2}], "vias": []}
        r2 = self.run_audit(bad)
        self.assertIn("ROUTE_ARC_NOT_TANGENT", [e["code"] for e in r2["errors"]])

    def test_inner_layer_single_net_and_unplanned_net_rejected(self):
        # L-138: EN/IO2 are now explicitly allowed on inner L3 (layer16); an unplanned IO0 trace there is not.
        geo = {"lines": [{"id": "e", "net": "IO0", "layer": 16, "x1": 0, "y1": 0, "x2": 1, "y2": 0, "w": .2}], "arcs": [], "vias": []}
        r = self.run_audit(geo, plan=True)
        codes = [e["code"] for e in r["errors"]]
        self.assertIn("ROUTE_LAYER_NOT_ALLOWED", codes)
        self.assertIn("ROUTE_INNER_LAYER_SINGLE_NET", codes)
        geo["lines"][0]["net"] = "NOT_IN_PLAN"
        self.assertIn("ROUTE_UNPLANNED_NET", [e["code"] for e in self.run_audit(geo, plan=True)["errors"]])


if __name__ == "__main__":
    unittest.main()
