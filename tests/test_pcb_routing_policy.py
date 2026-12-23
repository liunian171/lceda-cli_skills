"""Offline tests for the generic, policy-driven PCB routing auditor (no EDA)."""
import copy
import importlib.util
import json
import math
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/audit/pcb-routing-policy-audit.py"
SCHEMA_PATH = ROOT / "schemas/pcb-routing-policy.schema.json"
LEGACY = ROOT / "scripts/audit/pcb-route-geometry-audit.py"

spec = importlib.util.spec_from_file_location("pcb_routing_policy_audit", SCRIPT)
audit_mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit_mod)


def base_policy():
    return {
        "schema": "lceda-pcb-routing-policy-v1",
        "name": "unit-test-policy",
        "unclassified_nets": "ignore",
        "classes": {
            "signal": {
                "layers": [1, 2],
                "min_track_width_mm": 0.15,
                "max_track_width_mm": 0.5,
                "bend": {"radius_ratio_min": 2.5, "radius_ratio_max": 3.5, "abs_min_mm": 0.15},
            },
            "power": {
                "min_track_width_mm": 0.25,
                "pour": {"required": True, "layers": [1, 2], "require_filled": True},
                "bend": {"radius_ratio_min": 2.0, "radius_ratio_max": 4.0, "abs_min_mm": 0.15},
            },
            "diff": {"layers": [1, 2], "diagonal": {"max_length_mm": 3.5}},
            "analog": {
                "layers": [1],
                "max_vias": 0,
                "reference": {"required": True, "layer": 15, "net": "GND", "kind": "ground_plane"},
            },
        },
        "nets": {
            "SIG": {"class": "signal"},
            "PWR": {"class": "power"},
            "USB_DP": {"class": "diff"},
            "USB_DM": {"class": "diff"},
            "VIN_SENSE": {"class": "analog"},
        },
        "via_in_pad": {"default": "allow"},
        "assembly": {"require_recorded_plan": True, "plan": "top_only", "allowed_sides": ["top", "bottom"]},
        "ground": {"net": "GND", "min_vias": 1},
        "stackup": {"total_mm_range": [0.8, 2.5], "required_planes": [{"layer": 15, "net": "GND", "kind": "ground_plane"}]},
        "test_points": {"required_nets": ["VIN_SENSE"], "layers": [1, 2]},
        "signoff": {"require_native_drc": True, "allow_connection_errors": False},
        "waivers": [],
    }


def base_geo():
    return {
        "lines": [
            {"id": "l1", "net": "SIG", "layer": 1, "x1": 0, "y1": 0, "x2": 2, "y2": 0, "w": 0.254},
            {"id": "l2", "net": "GND", "layer": 1, "x1": 0, "y1": 3, "x2": 2, "y2": 3, "w": 0.254},
        ],
        "arcs": [],
        "vias": [{"id": "v1", "net": "GND", "x": 2, "y": 3, "dia": 0.61, "hole": 0.305}],
        "pours": [{"id": "p1", "net": "GND", "layer": 15, "kind": "plane", "filled": True}],
        "pads": [],
        "components": [{"ref": "U1", "layer": 1}],
        "testPoints": [{"ref": "TP1", "net": "VIN_SENSE", "x": 1, "y": 1, "layer": 1, "accessible": True}],
        "stackup": {"totalThicknessMm": 1.6},
        "drc": {"state": "passed", "violations": []},
    }


class TestPcbRoutingPolicyAudit(unittest.TestCase):
    def run_audit(self, geo, policy):
        return audit_mod.audit(geo, policy)

    def codes(self, result, bucket="errors"):
        return [x["code"] for x in result[bucket]]

    def test_valid_minimal_policy_passes(self):
        r = self.run_audit(base_geo(), base_policy())
        self.assertTrue(r["ok"], r["errors"])
        self.assertEqual(r["verdict"], "PASS")
        self.assertEqual(r["counts"]["errors"], 0)
        self.assertEqual(r["summary"]["lines"], 2)
        self.assertEqual(r["summary"]["drcState"], "passed")
        self.assertEqual(r["nets"]["SIG"]["class"], "signal")
        self.assertEqual(r["nets"]["SIG"]["widthsMm"], [0.254])
        self.assertNotIn("VIN_SENSE", r["nets"])  # a required test point alone is not a routed net

    def test_schema_and_shipped_policies(self):
        import jsonschema
        schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        for rel in ("rules/pcb-routing-policy.yaml", "examples/pcb-routing/policy-example.yaml", "examples/pcb-routing/policy-liangshan-example.yaml"):
            doc = yaml.safe_load((ROOT / rel).read_text(encoding="utf-8"))
            jsonschema.validate(doc, schema)
            self.assertEqual(doc["schema"], "lceda-pcb-routing-policy-v1")

    def test_track_width_and_layer_class_limits(self):
        geo = base_geo()
        geo["lines"][0]["w"] = 0.10
        r = self.run_audit(geo, base_policy())
        self.assertIn("ROUTE_TRACK_WIDTH_BELOW_MIN", self.codes(r))
        geo["lines"][0]["w"] = 0.80
        r = self.run_audit(geo, base_policy())
        self.assertIn("ROUTE_TRACK_WIDTH_ABOVE_MAX", self.codes(r))
        geo["lines"][0]["w"] = 0.254
        geo["lines"][0]["layer"] = 16
        r = self.run_audit(geo, base_policy())
        self.assertIn("ROUTE_LAYER_NOT_ALLOWED", self.codes(r))
        geo["lines"][0]["layer"] = 2
        self.assertTrue(self.run_audit(geo, base_policy())["ok"])

    def test_power_pour_must_exist_be_filled_and_cover_required_layers(self):
        geo = base_geo()
        geo["lines"].append({"id": "p", "net": "PWR", "layer": 1, "x1": 5, "y1": 5, "x2": 8, "y2": 5, "w": 0.5})
        r = self.run_audit(geo, base_policy())
        self.assertIn("ROUTE_POUR_REQUIRED_MISSING", self.codes(r))
        geo["pours"].append({"id": "pp1", "net": "PWR", "layer": 1, "filled": True})
        r = self.run_audit(geo, base_policy())
        self.assertEqual(self.codes(r), ["ROUTE_POUR_REQUIRED_LAYER_MISSING"])
        geo["pours"].append({"id": "pp2", "net": "PWR", "layer": 2, "filled": False})
        r = self.run_audit(geo, base_policy())
        self.assertIn("ROUTE_POUR_REQUIRED_LAYER_MISSING", self.codes(r))
        self.assertNotIn("ROUTE_POUR_NOT_FILLED", self.codes(r))  # one filled pour exists; layer 2 is still missing
        geo["pours"][-1]["filled"] = True
        self.assertTrue(self.run_audit(geo, base_policy())["ok"])
        # If no PWR pour is filled at all, fail with the unfilled-specific code.
        geo["pours"][-2]["filled"] = False
        geo["pours"][-1]["filled"] = False
        self.assertIn("ROUTE_POUR_NOT_FILLED", self.codes(self.run_audit(geo, base_policy())))

    def test_arc_radius_ratio_is_relative_to_track_width(self):
        # 90-degree arc: chord = r * sqrt(2).
        def arc(radius, width):
            chord = radius * math.sqrt(2)
            return {"id": "a", "net": "SIG", "layer": 1, "x1": 0, "y1": 0, "x2": chord, "y2": 0, "angle": 90, "w": width}
        geo = base_geo()
        geo["lines"] = []
        geo["arcs"] = [arc(0.762, 0.254)]  # 3W → passes [2.5,3.5]
        r = self.run_audit(geo, base_policy())
        self.assertTrue(r["ok"], r["errors"])
        geo["arcs"] = [arc(0.30, 0.254)]  # 1.18W → below ratio floor, and > abs .15
        self.assertIn("ROUTE_ARC_RADIUS_RATIO_BELOW_MIN", self.codes(self.run_audit(geo, base_policy())))
        geo["arcs"] = [arc(0.10, 0.254)]  # also below abs floor
        self.assertIn("ROUTE_ARC_RADIUS_ABS_OUT_OF_RANGE", self.codes(self.run_audit(geo, base_policy())))
        geo["arcs"] = [arc(1.50, 0.50)]  # ratio 3 passes; test class signal max width .5
        self.assertTrue(self.run_audit(geo, base_policy())["ok"])
        geo["arcs"] = [arc(2.0, 0.254)]  # ratio 7.87 > 3.5
        self.assertIn("ROUTE_ARC_RADIUS_RATIO_ABOVE_MAX", self.codes(self.run_audit(geo, base_policy())))

    def test_teardrops_are_not_treated_as_route_bends(self):
        geo = base_geo()
        geo["lines"] = []
        geo["arcs"] = [{"id": "t", "net": "SIG", "layer": 1, "x1": 0, "y1": 0, "x2": 0.2, "y2": 0, "angle": 45, "w": 0.254, "arcRole": "teardrop"}]
        self.assertTrue(self.run_audit(geo, base_policy())["ok"])

    def test_serpentine_arcs_skip_normal_bend_band_and_keep_length(self):
        # 5 mil radius on a 6 mil trace is normal for memory-bus serpentine
        # (Liangshan Pi), but would fail the normal bend abs/ratio band.
        r, w = 0.127, 0.254
        chord = r * math.sqrt(2)
        geo = base_geo(); geo["lines"] = []
        geo["arcs"] = [{"id": "m1", "net": "SIG", "layer": 1, "x1": 0, "y1": 0, "x2": chord, "y2": 0, "angle": 90, "w": w, "arcRole": "serpentine"}]
        r_ok = self.run_audit(geo, base_policy())
        self.assertTrue(r_ok["ok"], r_ok["errors"])
        self.assertAlmostEqual(r_ok["nets"]["SIG"]["copperLengthMm"], r * math.pi / 2, places=3)
        # Without the role annotation the normal bend rule would flag it.
        del geo["arcs"][0]["arcRole"]
        r_bad = self.run_audit(geo, base_policy())
        self.assertIn("ROUTE_ARC_RADIUS_ABS_OUT_OF_RANGE", self.codes(r_bad))

    def test_length_tuning_groups(self):
        geo = base_geo()
        geo["lines"] = [
            {"id": "dp", "net": "USB_DP", "layer": 1, "x1": 0, "y1": 0, "x2": 5.0, "y2": 0, "w": 0.2},
            {"id": "dm", "net": "USB_DM", "layer": 1, "x1": 0, "y1": 1, "x2": 5.20, "y2": 1, "w": 0.2},
        ]
        p = base_policy()
        p["length_tuning"] = {"groups": [{"name": "USB", "nets": ["USB_DP", "USB_DM"], "tolerance_mm": 0.10}]}
        r = self.run_audit(geo, p)
        self.assertIn("ROUTE_LENGTH_GROUP_SKEW_EXCEEDED", self.codes(r))
        geo["lines"][1]["x2"] = 5.05
        r = self.run_audit(geo, p)
        self.assertTrue(r["ok"], r["errors"])
        self.assertIn("ROUTE_LENGTH_GROUP_OK", self.codes(r, "infos"))
        g = r["checks"]["lengthTuning"][0]
        self.assertAlmostEqual(g["spreadMm"], 0.05, places=3)
        p["length_tuning"]["groups"][0]["nets"] = ["USB_DP", "NOT_ROUTED"]
        r = self.run_audit(geo, p)
        self.assertIn("ROUTE_LENGTH_GROUP_NET_MISSING", self.codes(r))

    def test_coincident_vias_and_overlapping_holes(self):
        geo = base_geo()
        geo["vias"] = [
            {"id": "vg1", "net": "GND", "x": 1.0, "y": 1.0, "hole": 0.2, "dia": 0.45},
            {"id": "vg2", "net": "GND", "x": 1.0, "y": 1.0, "hole": 0.2, "dia": 0.45},
            {"id": "vg3", "net": "GND", "x": 1.0, "y": 1.0, "hole": 0.2, "dia": 0.45},
        ]
        p = base_policy()
        r = self.run_audit(geo, p)
        self.assertIn("ROUTE_COINCIDENT_VIA_GROUP", self.codes(r))
        group = r["checks"]["viaIntegrity"]["coincidentGroups"][0]
        self.assertEqual(group["count"], 3)
        self.assertEqual(group["excess"], 2)
        self.assertEqual(r["summary"]["coincidentViaExcess"], 2)
        geo["vias"] = [
            {"id": "a", "net": "GND", "x": 1.0, "y": 1.0, "hole": 0.4, "dia": 0.6},
            {"id": "b", "net": "GND", "x": 1.3, "y": 1.0, "hole": 0.4, "dia": 0.6},
        ]
        r = self.run_audit(geo, p)
        self.assertIn("ROUTE_VIA_HOLE_OVERLAP", self.codes(r))
        geo["vias"][1]["x"] = 2.0
        r = self.run_audit(geo, p)
        self.assertTrue(r["ok"], r["errors"])
        self.assertEqual(r["checks"]["viaIntegrity"]["coincidentGroups"], [])
        self.assertEqual(r["checks"]["viaIntegrity"]["overlappingHoles"], [])
        # Same-location vias for different nets are called out as a short risk.
        geo["vias"] = [
            {"id": "g", "net": "GND", "x": 1.0, "y": 1.0, "hole": 0.2, "dia": 0.45},
            {"id": "s", "net": "SIG", "x": 1.0, "y": 1.0, "hole": 0.2, "dia": 0.45},
        ]
        r = self.run_audit(geo, p)
        self.assertIn("ROUTE_COINCIDENT_VIA_DIFFERENT_NETS", self.codes(r))

    def test_long_diagonal_only_where_class_limits_it(self):
        geo = base_geo()
        geo["lines"] = [{"id": "d", "net": "USB_DP", "layer": 1, "x1": 0, "y1": 0, "x2": 5, "y2": 5, "w": 0.2}]
        r = self.run_audit(geo, base_policy())
        self.assertIn("ROUTE_LONG_DIAGONAL", self.codes(r))
        geo["lines"][0]["net"] = "SIG"  # signal class has no diagonal cap
        self.assertTrue(self.run_audit(geo, base_policy())["ok"])
        p = base_policy()
        p["classes"]["signal"]["diagonal"] = {"max_length_mm": None}
        geo["lines"][0]["net"] = "SIG"
        self.assertTrue(self.run_audit(geo, p)["ok"])

    def test_via_limit_and_analog_top_only(self):
        geo = base_geo()
        geo["lines"].append({"id": "a-line", "net": "VIN_SENSE", "layer": 1, "x1": 0, "y1": 5, "x2": 1, "y2": 5, "w": 0.254})
        geo["vias"].append({"id": "av", "net": "VIN_SENSE", "x": 1, "y": 5})
        r = self.run_audit(geo, base_policy())
        self.assertIn("ROUTE_VIA_LIMIT_EXCEEDED", self.codes(r))
        self.assertEqual(r["summary"]["drcState"], "passed")  # DRC evidence alone is not enough
        geo["vias"] = geo["vias"][:1]
        geo["lines"][-1]["layer"] = 2
        r = self.run_audit(geo, base_policy())
        self.assertIn("ROUTE_LAYER_NOT_ALLOWED", self.codes(r))

    def test_via_in_pad_forbid_filled_only_restricted(self):
        geo = base_geo()
        geo["pads"] = [{"ref": "U1", "pin": "1", "net": "SIG", "layer": 1, "bbox": [0.9, -0.1, 1.1, 0.1]}]
        geo["vias"].append({"id": "vp", "net": "SIG", "x": 1, "y": 0, "filled": False})
        geo["lines"][0]["x2"] = 1.0
        p = base_policy()
        p["via_in_pad"] = {"default": "forbid", "allow_filled": True}
        r = self.run_audit(geo, p)
        self.assertIn("ROUTE_VIA_IN_PAD_FORBIDDEN", self.codes(r))
        p["via_in_pad"] = {"default": "filled_only", "allow_filled": True}
        r = self.run_audit(geo, p)
        self.assertIn("ROUTE_VIA_IN_PAD_UNFILLED", self.codes(r))
        geo["vias"][-1]["filled"] = True
        self.assertTrue(self.run_audit(geo, p)["ok"])
        geo["vias"][-1]["filled"] = False
        p["via_in_pad"] = {"default": "restricted", "allow_filled": True, "allowed": [{"ref": "U1", "pad": "1", "net": "SIG", "reason": "fanout test"}], "evidence": "fab capability + prototype exception"}
        r = self.run_audit(geo, p)
        self.assertTrue(r["ok"], r["errors"])
        self.assertIn("ROUTE_VIA_IN_PAD_RESTRICTED_ALLOWED", self.codes(r, "infos"))

    def test_testpoint_coverage_and_layer(self):
        geo = base_geo()
        geo["testPoints"] = []
        r = self.run_audit(geo, base_policy())
        self.assertIn("ROUTE_TEST_POINT_MISSING", self.codes(r))
        geo["testPoints"] = [{"ref": "TP1", "net": "VIN_SENSE", "x": 1, "y": 1, "layer": 16}]
        r = self.run_audit(geo, base_policy())
        self.assertIn("ROUTE_TEST_POINT_LAYER_NOT_ALLOWED", self.codes(r))

    def test_reference_plane_and_ground_stitching(self):
        geo = base_geo()
        geo["pours"] = []
        r = self.run_audit(geo, base_policy())
        self.assertEqual(self.codes(r).count("ROUTE_REFERENCE_PLANE_MISSING"), 1)  # deduped across top-level + class ref
        geo = base_geo()
        p = base_policy()
        p["ground"]["min_vias"] = 3
        r = self.run_audit(geo, p)
        self.assertIn("ROUTE_GROUND_STITCHING_BELOW_MIN", self.codes(r))

    def test_drc_missing_not_checked_and_open_connection_intermediate(self):
        geo = base_geo()
        del geo["drc"]
        self.assertIn("DRC_EVIDENCE_MISSING", self.codes(self.run_audit(geo, base_policy())))
        geo["drc"] = {"state": "notChecked", "violations": []}
        r = self.run_audit(geo, base_policy())
        self.assertIn("DRC_NOT_EXECUTED", self.codes(r))
        geo["drc"] = {"state": "failed", "violations": [{"type": "Connection Error"}]}
        r = self.run_audit(geo, base_policy())
        self.assertIn("DRC_VIOLATIONS", self.codes(r))
        p = base_policy()
        p["signoff"]["allow_connection_errors"] = True
        r = self.run_audit(geo, p)
        self.assertTrue(r["ok"], r["errors"])
        self.assertIn("DRC_OPEN_CONNECTIONS_ALLOWED", self.codes(r, "warnings"))
        geo["drc"]["violations"].append({"type": "Clearance Error"})
        r = self.run_audit(geo, p)
        self.assertIn("DRC_VIOLATIONS", self.codes(r))

    def test_assembly_side_plan_detects_bottom_components(self):
        geo = base_geo()
        geo["components"].append({"ref": "Q1", "layer": "bottom"})
        r = self.run_audit(geo, base_policy())
        self.assertIn("ASSEMBLY_BOTTOM_NOT_APPROVED", self.codes(r))
        p = base_policy()
        p["assembly"].update({"plan": "double_sided", "allowed_sides": ["top", "bottom"]})
        self.assertTrue(self.run_audit(geo, p)["ok"])
        p["assembly"]["plan"] = None
        r = self.run_audit(geo, p)
        self.assertIn("ASSEMBLY_PLAN_MISSING", self.codes(r))
        p["assembly"]["plan"] = "top_only"
        p["assembly"]["allowed_sides"] = ["top"]
        r = self.run_audit(geo, p)
        self.assertIn("ASSEMBLY_BOTTOM_NOT_APPROVED", self.codes(r))

    def test_stackup_total_thickness_range(self):
        geo = base_geo()
        geo["stackup"]["totalThicknessMm"] = 0.177
        r = self.run_audit(geo, base_policy())
        self.assertIn("STACKUP_TOTAL_OUT_OF_RANGE", self.codes(r))
        geo["stackup"] = {}
        r = self.run_audit(geo, base_policy())
        self.assertIn("STACKUP_EVIDENCE_MISSING", self.codes(r))

    def test_unclassified_nets_and_waiver_behavior(self):
        geo = base_geo()
        geo["lines"].append({"id": "u", "net": "OTHER", "layer": 1, "x1": 0, "y1": 6, "x2": 1, "y2": 6, "w": 0.254})
        p = base_policy()
        p["unclassified_nets"] = "warn"
        r = self.run_audit(geo, p)
        self.assertTrue(r["ok"])
        self.assertIn("ROUTE_NET_UNCLASSIFIED", self.codes(r, "warnings"))
        p["unclassified_nets"] = "error"
        self.assertIn("ROUTE_NET_UNCLASSIFIED", self.codes(self.run_audit(geo, p)))
        geo = base_geo()
        geo["lines"][0]["w"] = 0.05
        p = base_policy()
        p["waivers"] = [{"code": "ROUTE_TRACK_WIDTH_BELOW_MIN", "net": "SIG", "reason": "documented demo only"}]
        r = self.run_audit(geo, p)
        self.assertTrue(r["ok"], r["errors"])
        self.assertEqual(r["counts"]["waived"], 1)
        p["waivers"][0]["reason"] = ""
        r = self.run_audit(geo, p)
        self.assertIn("ROUTE_TRACK_WIDTH_BELOW_MIN", self.codes(r))

    def test_cli_writes_report_and_exit_status(self):
        with tempfile.TemporaryDirectory() as d:
            g, pth, out = (Path(d) / n for n in ("geo.json", "policy.yaml", "out.json"))
            g.write_text(json.dumps(base_geo()), encoding="utf-8")
            pth.write_text(yaml.safe_dump(base_policy(), allow_unicode=True), encoding="utf-8")
            proc = subprocess.run([sys.executable, str(SCRIPT), "--geometry", str(g), "--policy", str(pth), "--out", str(out)], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            r = json.loads(out.read_text(encoding="utf-8"))
            self.assertTrue(r["ok"])
            geo = base_geo()
            geo["drc"] = {"state": "notChecked", "violations": []}
            g.write_text(json.dumps(geo), encoding="utf-8")
            proc = subprocess.run([sys.executable, str(SCRIPT), "--geometry", str(g), "--policy", str(pth), "--out", str(out)], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 1)
            self.assertIn("DRC_NOT_EXECUTED", [e["code"] for e in json.loads(out.read_text(encoding="utf-8"))["errors"]])

    def test_legacy_geometry_audit_thresholds_can_be_overridden(self):
        # A 0.8 mm 90-degree arc with no adjacent straight is enough to show the
        # old fixed [.15,.5] ceiling is configurable; radius 0.8 is valid here.
        chord = 0.8 * math.sqrt(2)
        geo = {"lines": [], "arcs": [{"id": "r", "net": "N", "layer": 1, "x1": 0, "y1": 0, "x2": chord, "y2": 0, "angle": 90, "w": 0.254}], "vias": []}
        with tempfile.TemporaryDirectory() as d:
            gi, go = Path(d) / "geo.json", Path(d) / "out.json"
            gi.write_text(json.dumps(geo), encoding="utf-8")
            p = subprocess.run([sys.executable, str(LEGACY), str(gi), str(go)], capture_output=True, text=True)
            self.assertEqual(p.returncode, 1)
            self.assertIn("ROUTE_ARC_RADIUS_OUT_OF_RANGE", [e["code"] for e in json.loads(go.read_text(encoding="utf-8"))["errors"]])
            p = subprocess.run([sys.executable, str(LEGACY), str(gi), str(go), "--arc-r-max-mm", "1.0"], capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
            # And the tight legacy diagonal cap can be raised for reviewed non-USB classes.
            geo = {"lines": [{"id": "d", "net": "N", "layer": 1, "x1": 0, "y1": 0, "x2": 5, "y2": 5, "w": 0.254}], "arcs": [], "vias": []}
            gi.write_text(json.dumps(geo), encoding="utf-8")
            p = subprocess.run([sys.executable, str(LEGACY), str(gi), str(go)], capture_output=True, text=True)
            self.assertEqual(p.returncode, 1)
            p = subprocess.run([sys.executable, str(LEGACY), str(gi), str(go), "--max-long-diagonal-mm", "20"], capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)


if __name__ == "__main__":
    unittest.main()
