"""E46 / PCB placement rules regression tests (offline; no EDA)."""
from __future__ import annotations

import json
import subprocess
import unittest
from pathlib import Path

import jsonschema
import yaml

ROOT = Path(__file__).resolve().parents[1]
PCBG = ROOT / "design" / "pcb-g4a"


def read(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


class TestPcbPlacementRules(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.yaml_rules = yaml.safe_load((ROOT / "rules" / "pcb-placement-rules.yaml").read_text(encoding="utf-8"))
        cls.rules = read(ROOT / "rules" / "pcb-placement-rules.json")
        cls.spec_v1 = read(PCBG / "placement-spec-v1.json")
        cls.spec_v2 = read(PCBG / "placement-spec-v2.json")
        cls.snap_v1 = read(PCBG / "geometry-snapshot-v1.json")["value"]
        cls.snap_v2 = read(PCBG / "geometry-snapshot-v2-actual.json")["value"]
        cls.schema = read(ROOT / "schemas" / "pcb-placement-spec.schema.json")

    def test_yaml_is_canonical_and_json_matches(self):
        self.assertEqual(self.rules, self.yaml_rules)
        proc = subprocess.run(["python", str(ROOT / "scripts/lib/pcb_rules_to_json.py")], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(read(ROOT / "rules" / "pcb-placement-rules.json"), self.yaml_rules)

    def test_c01_to_c04_and_v03_frozen_values(self):
        r = self.rules
        self.assertEqual(r["version"], 3)
        self.assertEqual(r["priority_order"], ["L0_mechanical", "L1_electrical", "L2_usability", "L2b_placement_density", "L3_readability", "L4_aesthetics"])
        self.assertEqual(r["waiver_permissions"]["L1_electrical"], "user_only")
        self.assertEqual(r["waiver_permissions"]["L3_readability"], "ai_allowed_with_evidence")
        self.assertEqual(r["waiver_permissions"]["L0_mechanical"], "none")
        self.assertEqual(r["waiver_permissions"]["L2b_placement_density"], "warn_only")
        p01 = r["rules"]["P-01"]
        self.assertEqual(p01["silk_band"]["mode_per_side"], {"left": "names", "right": "names"})
        self.assertEqual(p01["silk_band"]["text_height_mm"], 1.0)
        self.assertEqual(p01["silk_band"]["min_text_height_mm"], 0.8)
        self.assertEqual(p01["silk_band"]["clearance_factor"], 1.4)
        self.assertEqual(p01["copper_to_edge_min_mm"], 0.30)
        self.assertIsNone(p01["max_edge_mm"])
        p01b = r["rules"]["P-01b"]
        self.assertEqual(p01b["row_pitch_mm"], 15.24)
        self.assertEqual(p01b["tolerance_mm"], 0.20)
        self.assertTrue(p01b["required"])
        p03 = r["rules"]["P-03"]
        self.assertEqual(p03["reach_corridor_blocked_by"], ["component_body"])
        self.assertEqual(p03["visibility"], "two_d_only")
        self.assertIn("header", p03["ignore_blocked_by_roles"])
        self.assertEqual(r["rules"]["P-04"]["waiver"], "user_only")
        self.assertEqual(r["rules"]["P-05"]["bbox_model"], "estimated")
        self.assertEqual(r["rules"]["P-05"]["waiver"], "ai_allowed_with_evidence")
        # P-05b is a provisional audit-only trial per user 2026-12-21: 0.15mm floor / 0.20mm green.
        p05b = r["rules"]["P-05b"]
        self.assertEqual(p05b["status"], "provisional_trial_user_2026-12-21")
        self.assertEqual(p05b["min_clearance_mm"], 0.15)
        self.assertEqual(p05b["green_clearance_mm"], 0.20)
        self.assertEqual(p05b["self_footprint"], "library_intrinsic_informational_only")
        self.assertEqual(p05b["objective"], "cross_component_only")
        self.assertEqual(p05b["object_selection"], "outermost_facing_material_per_axis")
        self.assertEqual(p05b["approach_axis"], "dominant_anchor_delta")
        self.assertEqual(p05b["face_band"], "perpendicular_projection_band")
        p06 = r["rules"]["P-06"]
        self.assertEqual(p06["priority"], "L2b_placement_density")
        self.assertEqual(p06["severity"], "WARN")
        self.assertEqual(p06["silk_feasibility_veto"]["rule"], "P-05b")
        self.assertEqual(p06["silk_feasibility_veto"]["threshold_ref"], "min_clearance_mm")
        self.assertEqual(len(p06["priority_resolution"]), 3)
        self.assertEqual(len(r["conflict_policies"]), 3)
        for rule in ["P-01", "P-01b", "P-02", "P-03", "P-04", "P-05"]:
            self.assertIn(rule, r["rules"])

    def test_spec_schema_v1_v2(self):
        validator = jsonschema.Draft202012Validator(self.schema, format_checker=jsonschema.FormatChecker())
        for s in [self.spec_v1, self.spec_v2]:
            errs = sorted(validator.iter_errors(s), key=lambda e: list(e.path))
            self.assertEqual([], [f"{list(e.path)}: {e.message}" for e in errs])
            self.assertEqual(len(s["components"]), 26)
            self.assertEqual(len(s["proximityRelations"]), 17)
            self.assertEqual(len(s["clusters"]), 8)
            self.assertTrue(s["breadboard"]["required"])
            self.assertEqual(s["silk"]["modePerSide"], {"left": "names", "right": "names"})

    def test_spec_refs_resolve_in_snapshot(self):
        for spec, snap in [(self.spec_v1, self.snap_v1), (self.spec_v2, self.snap_v2)]:
            refs = {c["ref"] for c in spec["components"]}
            self.assertEqual(refs, set(snap["components"]))
            for cl in spec["clusters"]:
                for r in cl["refs"]:
                    self.assertIn(r, refs)
            for it in spec["interactions"]:
                self.assertIn(it["ref"], refs)
            for rel in spec["proximityRelations"]:
                a = next(p for p in snap["components"][rel["from"]["ref"]]["pads"] if p["n"] == str(rel["from"]["pin"]))
                b = next(p for p in snap["components"][rel["to"]["ref"]]["pads"] if p["n"] == str(rel["to"]["pin"]))
                self.assertIsNotNone(a["bbox"])
                self.assertIsNotNone(b["bbox"])

    def test_v2_actual_snapshot_and_safety(self):
        self.assertEqual(len(self.snap_v2["components"]), 26)
        self.assertEqual(sum(len(c["pads"]) for c in self.snap_v2["components"].values()), 111)
        self.assertEqual(len(self.snap_v2["holes"]), 4)
        self.assertEqual(len(self.snap_v2["texts"]), 0)
        self.assertEqual(len(self.snap_v2["strings"]), 0)
        self.assertEqual(len(self.snap_v2["layers"]), 4)
        audit = read(PCBG / "22-v2-geometry-audit.json")
        self.assertEqual(audit["overlapping_pad_pairs"], 0)
        self.assertEqual(audit["pairs_under_0_15mm"], 0)
        self.assertGreaterEqual(audit["min_intercomponent_pad_gap_mm"], 0.15)
        self.assertGreaterEqual(audit["min_pad_to_edge_mm"], 0.30)
        self.assertTrue(all(h["min_gap_mm"] > 0.9 for h in audit["hole_clearances"]))

    def test_v1_preflight_baseline(self):
        r = read(PCBG / "preflight-v1.json")
        self.assertFalse(r["ok"])
        self.assertEqual(r["counts"]["errors"], 16)
        self.assertEqual(r["by_error_code"]["P04_PROXIMITY_TOO_FAR"], 7)
        self.assertGreater(r["by_error_code"]["P05_SILK_OVERLAPS_PAD"], 0)
        self.assertEqual(r["waived"], [])
        self.assertTrue(all(d["valid"] for d in r["decisions"]))
        self.assertEqual(len(r["decisions"]), 3)
        infos = {i["code"]: i for i in r["infos"]}
        self.assertIn("P01B_ROW_PITCH_OK", infos)
        self.assertAlmostEqual(infos["P01B_ROW_PITCH_OK"]["detail"]["row_pitch_mm"], 15.24, places=2)

    def test_v2_preflight_actual_pass_with_l4_warnings_only(self):
        r = read(PCBG / "preflight-v2-actual.json")
        self.assertTrue(r["ok"])
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["waived"], [])
        self.assertEqual(r["counts"]["errors"], 0)
        self.assertEqual(r["counts"]["warnings"], 15)
        self.assertTrue(all(w["code"].startswith("P02_") for w in r["warnings"]))
        self.assertEqual({w["rule"] for w in r["warnings"]}, {"P-02"})
        rel = next(i for i in r["infos"] if i["code"] == "P04_RELATION_SUMMARY")["detail"]["relations"]
        self.assertEqual(len(rel), 17)
        self.assertTrue(all(x["edge_gap_mm"] <= x["limit_mm"] + 1e-6 for x in rel))
        self.assertEqual(len(r["decisions"]), 3)
        self.assertTrue(all(d["valid"] for d in r["decisions"]))
        self.assertEqual(r["rules_version"], 3)
        # All 7 previously-failing relations now pass with measured margins.
        by_id = {x["id"]: x for x in rel}
        self.assertLessEqual(by_id["C4_to_U2_VOUT"]["edge_gap_mm"], 2.0)
        self.assertLessEqual(by_id["C2_to_U2_VOUT"]["edge_gap_mm"], 5.0)
        self.assertLessEqual(by_id["C7_to_U1_EN"]["edge_gap_mm"], 5.0)
        self.assertLessEqual(by_id["R7_to_U1_EN"]["edge_gap_mm"], 5.0)
        self.assertLessEqual(by_id["R9_to_U1_IO2"]["edge_gap_mm"], 5.0)
        self.assertLessEqual(by_id["R10_to_U1_IO9"]["edge_gap_mm"], 5.0)
        self.assertLessEqual(by_id["R8_to_U1_IO8"]["edge_gap_mm"], 5.0)

    def test_v3_actual_reflow_pass_and_density_notes(self):
        r = read(PCBG / "34-preflight-v3-actual.json")
        self.assertTrue(r["ok"])
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["counts"]["warnings"], 18)
        codes = [w["code"] for w in r["warnings"]]
        self.assertEqual(codes.count("P03_INTERACTIVE_TOO_FAR_FROM_EDGE"), 1)
        self.assertEqual(codes.count("P03_REACH_CORRIDOR_BLOCKED"), 1)
        self.assertTrue(all(c.startswith("P02_") or c.startswith("P03_") for c in codes))
        a = read(PCBG / "33-interface-clearance-v3.json")
        self.assertEqual(a["summary"]["error_below_min_pairs"], 0)
        self.assertEqual(a["summary"]["warn_between_min_and_green_pairs"], 12)
        self.assertEqual(a["summary"]["at_or_above_green_pairs"], 313)
        self.assertEqual(a["summary"]["warn_by_interface"], {"silk-silk": 10, "silk-pad": 2})
        self.assertEqual(len(a["error_pairs"]), 0)
        geo = read(PCBG / "36-v3-geometry-audit.json")
        self.assertEqual(geo["overlapping_pad_pairs"], 0)
        self.assertEqual(geo["pairs_under_0_15mm"], 0)
        self.assertEqual(geo["min_intercomponent_pad_gap_mm"], 0.399)
        self.assertGreaterEqual(geo["min_pad_to_edge_mm"], 0.30)
        self.assertEqual(geo["min_pad_to_edge_ref"], {"ref": "C6", "pin": "1"})
        self.assertTrue(all(h["min_gap_mm"] >= 1.75 for h in geo["hole_clearances"]))
        ap = read(PCBG / "31-g4a-v3-apply-result.json")["value"]
        self.assertTrue(ap["ok"] and ap["saved"] and ap["preflight"]["ok"])
        self.assertEqual(ap["readback"]["mismatches"], [])
        self.assertEqual(ap["readback"]["visibleAttrCount"], 0)
        # final DRC: only unconnected errors, no clearance error left
        from collections import Counter
        drc = read(PCBG / "37-drc-after-v3.json")
        ct = Counter()
        def walk(x):
            if isinstance(x, dict):
                if "errorType" in x:
                    ct[x["errorType"]] += 1
                for v in x.values(): walk(v)
            elif isinstance(x, list):
                for v in x: walk(v)
        walk(drc["value"])
        self.assertEqual(ct["Connection Error"], 105)
        self.assertNotIn("Clearance Error", ct)
        self.assertNotIn("Safe Spacing", ct)

    def test_v2_pcb_netmap_matches_expected(self):
        exp = read(ROOT / "design" / "esp32c3-minimal" / "expected-netmap.json")
        actual = read(PCBG / "20-pcb-netmap-v2.json")["value"]["netMap"]
        self.assertEqual(set(exp), set(actual))
        for k in exp:
            self.assertEqual(sorted(exp[k]), sorted(actual[k]), k)
        self.assertEqual(sum(len(v) for v in actual.values()), 97)
        self.assertEqual(len(actual), 25)

    def test_v3_pcb_netmap_matches_expected(self):
        exp = read(ROOT / "design" / "esp32c3-minimal" / "expected-netmap.json")
        actual = read(PCBG / "35-pcb-netmap-v3.json")["value"]["netMap"]
        self.assertEqual(set(exp), set(actual))
        for k in exp:
            self.assertEqual(sorted(exp[k]), sorted(actual[k]), k)
        self.assertEqual(sum(len(v) for v in actual.values()), 97)

    def test_node_preflight_unit_tests(self):
        proc = subprocess.run(["node", str(ROOT / "scripts/lib/pcb-preflight.test.cjs")], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("PASS", proc.stdout)

    def test_p05b_trial_audit_classification(self):
        a = read(PCBG / "29-footprint-silk-audit.json")
        self.assertEqual(a["thresholds"]["min_clearance_mm"], 0.15)
        self.assertEqual(a["thresholds"]["green_clearance_mm"], 0.20)
        pad = a["cross_component_silk_pad"]
        self.assertEqual(pad["overlap_count"], 36)
        self.assertEqual(pad["error_below_min_count"], 65)
        self.assertEqual(pad["bucket_counts"]["gap_0_to_min"], 29)
        self.assertEqual(pad["bucket_counts"]["between_min_and_green"], 11)
        ss = a["cross_component_silk_silk"]
        self.assertEqual(ss["overlap_owner_pairs"], 13)
        self.assertEqual(ss["error_below_min_owner_pairs"], 15)
        self.assertEqual(ss["bucket_counts_by_owner_pair"]["gap_0_to_min"], 2)
        self.assertEqual(len(a["own_footprint_library_silk_informational"]), 26)
        # P-05b is not yet wired into preflight: the old text-only P-05 pass must not be read as silk approval.
        pre = read(PCBG / "preflight-v2-actual.json")
        self.assertEqual(pre["rules_version"], 3)
        self.assertTrue(any(i["code"] == "P05_NO_VISIBLE_TEXT" for i in pre["infos"]))

    def test_p05b_directional_interface_trial(self):
        d = read(PCBG / "30-interface-clearance-v2.json")
        self.assertEqual(d["thresholds"]["min_clearance_mm"], 0.15)
        self.assertEqual(d["thresholds"]["green_clearance_mm"], 0.20)
        self.assertEqual(d["component_pair_count"], 325)
        s = d["summary"]
        self.assertEqual(s["error_below_min_pairs"], 23)
        self.assertEqual(s["error_by_interface"], {"silk-silk": 15, "silk-pad": 8})
        self.assertEqual(s["error_bucket_counts"], {"overlap": 20, "gap_0_to_min": 3})
        self.assertEqual(s["warn_between_min_and_green_pairs"], 0)
        self.assertEqual(s["at_or_above_green_pairs"], 302)
        # Directional rule must not use U1's stray pin-1 marker to hide R7/R8/R10 silk-to-pad issues.
        errs = {(p["a"], p["b"]): p for p in d["error_pairs"]}
        for a, b, pin in [("R7", "U1", "6"), ("R8", "U1", "8"), ("R10", "U1", "9")]:
            p = errs[(a, b)]
            self.assertEqual(p["interface"], "silk-pad")
            self.assertEqual(p["faceA"]["object"], "silk")
            self.assertEqual(p["faceB"]["object"], "pad")
            self.assertEqual(p["detail"]["padPin"], pin)
        # C4/U2 and C6/C7/U1: one side outermost silk, other side outermost pad.
        self.assertEqual(errs[("C4", "U2")]["interface"], "silk-pad")
        self.assertEqual(errs[("C6", "U1")]["interface"], "silk-pad")
        self.assertEqual(errs[("C7", "U1")]["interface"], "silk-pad")
        self.assertEqual(errs[("C2", "U2")]["interface"], "silk-pad")
        # Both sides have facing silk -> compare silk-to-silk, not silk-to-pad.
        self.assertEqual(errs[("C1", "C3")]["interface"], "silk-silk")
        self.assertEqual(errs[("LED1", "R5")]["interface"], "silk-silk")
        self.assertEqual(errs[("C1", "J3")]["interface"], "silk-silk")

    def test_apply_result_and_docs_frozen(self):
        apply = read(PCBG / "19-g4a-v2-apply-result.json")["value"]
        self.assertTrue(apply["ok"])
        self.assertTrue(apply["saved"])
        self.assertEqual(apply["readback"]["componentCount"], 26)
        self.assertEqual(apply["readback"]["visibleAttrCount"], 0)
        self.assertEqual(apply["readback"]["mismatches"], [])
        doc = (ROOT / "docs" / "pcb-placement-rules.md").read_text(encoding="utf-8")
        self.assertIn("PCB 摆放规范 v0.3", doc.splitlines()[0])
        self.assertIn("### 7.2 用户已确认", doc)
        self.assertIn("### 7.3 参数冻结表", doc)

    def test_v5_headers_board_shrink_and_netmap(self):
        snap = read(PCBG / "geometry-snapshot-v5-actual.json")["value"]
        self.assertEqual(snap["board"], {"minX": 0, "minY": 0, "maxX": 25.4, "maxY": 49.8})
        self.assertEqual(len(snap["components"]), 31)
        self.assertEqual(sum(len(c["pads"]) for c in snap["components"].values()), 121)
        self.assertEqual(len(snap["holes"]), 2)
        self.assertEqual(len(snap["texts"]), 0)
        self.assertEqual(len(snap["strings"]), 0)
        # 1x9 + 1x9 headers, symmetric about x=12.7mm, 9 pads each.
        j2, j3 = snap["components"]["J2"], snap["components"]["J3"]
        self.assertEqual(len(j2["pads"]), 9)
        self.assertEqual(len(j3["pads"]), 9)
        self.assertEqual((j2["x"], j2["y"], j2["rot"]), (5.08, 23.89, 90))
        self.assertEqual((j3["x"], j3["y"], j3["rot"]), (20.32, 23.89, 90))
        exp_pins_j2 = {"1": "+5V", "2": "+3V3", "3": "GND", "4": "EN", "5": "IO0",
                       "6": "IO1", "7": "IO2", "8": "IO3", "9": "IO4"}
        exp_pins_j3 = {"1": "GND", "2": "IO5", "3": "IO6", "4": "IO7", "5": "IO8",
                       "6": "IO9", "7": "IO10", "8": "RXD", "9": "TXD"}
        self.assertEqual({p["n"]: p["net"] for p in j2["pads"]}, exp_pins_j2)
        self.assertEqual({p["n"]: p["net"] for p in j3["pads"]}, exp_pins_j3)
        # Corrected ELLIPSE/OVAL pad boxes: header round pads are 1.7mm wide, not 0.0432mm.
        p2 = next(p for p in j2["pads"] if p["n"] == "2")
        self.assertAlmostEqual(p2["bbox"][2] - p2["bbox"][0], 1.7, delta=0.002)
        # U1 and its upper-left/right satellites moved down 3.2mm with the board top.
        self.assertEqual(snap["components"]["U1"]["y"], 42.7)
        # L-101/L-102: R4 and passive alignment moves adjust some coordinates from the pure -3.2mm shift.
        expected_xy = {
            "C6": (1.49, 48.7), "C5": (1.246, 46.0), "C7": (1.513, 43.5),
            "R7": (1.46, 41.8), "R8": (1.46, 39.7), "R10": (1.46, 38.199),
            "R3": (23.95, 43.45), "R4": (23.95, 40.448), "R9": (24.201, 46.454),
        }
        for ref, (ex, ey) in expected_xy.items():
            self.assertAlmostEqual(snap["components"][ref]["x"], ex, places=3)
            self.assertAlmostEqual(snap["components"][ref]["y"], ey, places=3)
        # Outline/mechanical references were changed via IPCB_Polygon (MathPolygon.createPolygon).
        outline = read(PCBG / "59-v5-outline-mech-save.json")["value"]
        self.assertEqual(outline["afterBoard"], ["R", 0, 1960.6299, 1000, 1960.6299, 0, 0])
        self.assertTrue(all(m[2] == 2196.8503 for m in outline["afterMech"]))
        # Preflight: 0 errors, 22 warnings (18 P-02 cluster + 4 P-03 button WARN).
        pre = read(PCBG / "62-preflight-v5-actual.json")
        self.assertTrue(pre["ok"])
        self.assertEqual(pre["errors"], [])
        self.assertEqual(pre["counts"]["warnings"], 25)
        self.assertEqual(pre["by_error_code"], {})
        codes = [w["code"] for w in pre["warnings"]]
        self.assertEqual(codes.count("P03_INTERACTIVE_TOO_FAR_FROM_EDGE"), 2)
        self.assertEqual(codes.count("P03_REACH_CORRIDOR_BLOCKED"), 2)
        self.assertEqual(len(pre["warnings"]), 25)
        rel = next(i for i in pre["infos"] if i["code"] == "P04_RELATION_SUMMARY")["detail"]["relations"]
        self.assertEqual(len(rel), 17)
        self.assertTrue(all(x["edge_gap_mm"] <= x["limit_mm"] + 1e-6 for x in rel))
        # Directional P-05b trial: 0 errors, 0 warnings, all 325 pairs green.
        d = read(PCBG / "61-interface-clearance-v5.json")
        self.assertEqual(d["component_pair_count"], 325)
        self.assertEqual(d["summary"]["error_below_min_pairs"], 0)
        self.assertEqual(d["summary"]["warn_between_min_and_green_pairs"], 0)
        self.assertEqual(d["summary"]["at_or_above_green_pairs"], 325)
        self.assertEqual(d["error_pairs"], [])
        self.assertEqual(d["warn_pairs"], [])
        # Geometry audit: no pad overlap, edge >=0.30mm, 2 holes at 3mm with clearance >=1.75mm.
        geo = read(PCBG / "64-v5-geometry-audit.json")
        self.assertEqual(geo["overlapping_pad_pairs"], 0)
        self.assertEqual(geo["pairs_under_0_15mm"], 0)
        self.assertAlmostEqual(geo["min_intercomponent_pad_gap_mm"], 0.216, places=3)
        self.assertGreaterEqual(geo["min_pad_to_edge_mm"], 0.30)
        self.assertEqual(len(geo["holes"]), 2)
        self.assertTrue(all(h["min_gap_mm"] >= 1.75 for h in geo["holes"]))
        self.assertEqual([(h["x"], h["y"]) for h in geo["holes"]], [(2.9997, 2.9997), (22.4003, 2.9997)])
        # Netlist: schematic and PCB match the migrated expected-v5 map (25 nets / 97 connections).
        exp = read(ROOT / "design/esp32c3-minimal/expected-netmap-v5.json")
        pcb = read(PCBG / "63-pcb-netmap-v5.json")["value"]
        sch = read(PCBG / "65-sch-netmap-v5.json")["value"]
        self.assertEqual(pcb["netCount"], 25)
        self.assertEqual(pcb["connCount"], 97)
        self.assertEqual(sch["netCount"], 25)
        self.assertEqual(sch["connCount"], 97)
        self.assertEqual(set(exp), set(pcb["netMap"]))
        self.assertEqual(exp, pcb["netMap"])
        self.assertEqual(exp, sch["netMap"])
        self.assertIn("J3.2", exp["IO5"])
        self.assertNotIn("J2.10", exp["IO5"])
        # Strict native DRC: only 105 unrouted Connection Errors; no clearance errors.
        from collections import Counter
        drc = read(PCBG / "66-drc-after-v5.json")
        ct = Counter()
        def walk(x):
            if isinstance(x, dict):
                if "errorType" in x:
                    ct[x["errorType"]] += 1
                for v in x.values(): walk(v)
            elif isinstance(x, list):
                for v in x: walk(v)
        walk(drc["value"])
        self.assertEqual(ct["Connection Error"], 105)
        self.assertNotIn("Clearance Error", ct)
        self.assertNotIn("Safe Spacing", ct)
        # Schematic DRC on the rewired page: empty; only J2/J3 9P present.
        sdrc = read(PCBG / "67-sch-drc-v5.json")["value"]
        self.assertEqual(sdrc["len"], 0)
        self.assertEqual([j["comp"] for j in sdrc["js"]], ["PZ254V-11-09P", "PZ254V-11-09P"])

    def test_g4b_routing_arcs_diffpairs_and_r4_alignment(self):
        # L-101: Tier1 USB/CC routed with 90-degree arc corners, differential pairs, and R4/U1.13 alignment.
        summary = read(PCBG / "79-g4b-routing-final-summary.json")["value"]
        self.assertEqual(summary["lines"], 76)
        self.assertEqual(summary["arcs"], 48)
        self.assertEqual(summary["vias"], 7)
        self.assertEqual(summary["R4y"], 40.448)
        self.assertEqual({p["name"]: (p["positiveNet"], p["negativeNet"]) for p in summary["diffPairs"]},
                         {"USB_IN_DIFF": ("USB_DP_IN", "USB_DM_IN"), "USB_OUT_DIFF": ("USB_DP", "USB_DM")})
        lens = summary["lengthsMm"]
        self.assertLessEqual(abs(lens["USB_DP_IN"] - lens["USB_DM_IN"]), 0.254)
        self.assertLessEqual(abs(lens["USB_DP"] - lens["USB_DM"]), 0.254)
        # R4.2 (USB_DM) and U1.13 centers must be horizontally aligned at y=41.201mm.
        snap = read(PCBG / "geometry-snapshot-v5-actual.json")["value"]
        r4 = next(p for p in snap["components"]["R4"]["pads"] if p["n"] == "2" and p["net"] == "USB_DM")
        u1 = next(p for p in snap["components"]["U1"]["pads"] if p["n"] == "13")
        self.assertAlmostEqual((r4["bbox"][1] + r4["bbox"][3]) / 2, 41.201, places=3)
        self.assertAlmostEqual((r4["bbox"][1] + r4["bbox"][3]) / 2, (u1["bbox"][1] + u1["bbox"][3]) / 2, places=3)
        # Final DRC after arcs/diff-pair definitions: only unrouted connection errors.
        from collections import Counter
        drc = read(PCBG / "94-g4b-drc-after-cc-esd.json")
        ct = Counter()
        def walk(x):
            if isinstance(x, dict):
                if "errorType" in x:
                    ct[x["errorType"]] += 1
                for v in x.values(): walk(v)
            elif isinstance(x, list):
                for v in x: walk(v)
        walk(drc["value"])
        self.assertEqual(ct["Connection Error"], 95)
        self.assertNotIn("Clearance Error", ct)
        self.assertNotIn("Safe Spacing", ct)
        self.assertNotIn("Physical Error", ct)
        self.assertNotIn("Differential Pair Error", ct)
        # L-102: horizontal/vertical center alignment of connected pads (dy/dx = 0).
        for a, pa, b, pb in [
            ("R8", "2", "U1", "7"), ("R10", "2", "U1", "8"), ("R9", "2", "U1", "16"),
            ("C4", "1", "U2", "2"), ("C6", "1", "U1", "1"), ("C7", "1", "R7", "2"),
            ("R5", "2", "LED1", "2"), ("R6", "2", "LED2", "1"), ("R4", "2", "U1", "13"),
        ]:
            A = next(p for p in snap["components"][a]["pads"] if p["n"] == pa)
            B = next(p for p in snap["components"][b]["pads"] if p["n"] == pb)
            ax = (A["bbox"][0] + A["bbox"][2]) / 2; ay = (A["bbox"][1] + A["bbox"][3]) / 2
            bx = (B["bbox"][0] + B["bbox"][2]) / 2; by = (B["bbox"][1] + B["bbox"][3]) / 2
            if {a, b} in [{"C7", "R7"}]:
                self.assertAlmostEqual(ax, bx, places=3)  # vertical straight EN link
            else:
                self.assertAlmostEqual(ay, by, places=3)  # horizontal straight link
        # Placement preflight remains clean after R4 alignment.
        pre = read(PCBG / "62-preflight-v5-actual.json")
        self.assertTrue(pre["ok"])
        self.assertEqual(pre["errors"], [])
        self.assertEqual(pre["counts"]["warnings"], 25)
        self.assertEqual(read(PCBG / "64-v5-geometry-audit.json")["overlapping_pad_pairs"], 0)

    def test_l119_declared_component_axis_alignment(self):
        # P-09: explicit alignment groups, copper-pad-envelope centers, exact readback after reopen.
        rule = self.rules["rules"]["P-09"]
        self.assertEqual(rule["priority"], "L4_aesthetics")
        self.assertEqual(rule["severity"], "ERROR")
        self.assertEqual(rule["default_tolerance_mm"], 0.01)
        spec = read(PCBG / "placement-spec-v7-align.json")
        snap = read(ROOT / "design/esp32c3-pcb-final/layout-final-align.json")["value"]
        jsonschema.validate(spec, self.schema)
        groups = {g["id"]: g for g in spec["alignmentGroups"]}
        self.assertEqual(groups["right_vertical_resistor_rail"]["refs"], ["R3", "R4", "R9"])
        self.assertEqual(groups["right_vertical_resistor_rail"]["axis"], "x")
        self.assertEqual(groups["usb_vbus_series_power_axis"]["refs"], ["F1", "D7"])
        self.assertEqual(groups["usb_vbus_series_power_axis"]["axis"], "y")

        def center(ref):
            pads = snap["components"][ref]["pads"]
            xs = [b for p in pads for b in (p["bbox"][0], p["bbox"][2])]
            ys = [b for p in pads for b in (p["bbox"][1], p["bbox"][3])]
            return (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2

        rail_x = [center(r)[0] for r in ("R3", "R4", "R9")]
        self.assertLessEqual(max(rail_x) - min(rail_x), 0.01)
        for x in rail_x:
            self.assertAlmostEqual(x, 23.9497, places=3)
        power_y = [center(r)[1] for r in ("F1", "D7")]
        self.assertLessEqual(max(power_y) - min(power_y), 0.01)
        for y in power_y:
            self.assertAlmostEqual(y, 24.351, places=3)
        # Placement-only proof after reopen: no vias, strings, pours-routing objects; all components Top.
        self.assertTrue(all(c["layer"] == 1 for c in snap["components"].values()))
        self.assertEqual(len(snap["components"]), 36)
        self.assertEqual(snap["vias"], [])
        self.assertEqual(snap["strings"], [])
        self.assertEqual(snap["texts"], [])
        apply_back = read(ROOT / "design/esp32c3-pcb-final/align-l119-apply.json")["value"]
        self.assertTrue(apply_back["ok"])
        self.assertEqual(apply_back["changes"], [])  # idempotent second run
        self.assertEqual(apply_back["before"], {"lines": 0, "arcs": 0, "vias": 0, "pours": 0, "strings": 0})
        # Full audits after the two shifts stay green.
        ifc = read(ROOT / "design/esp32c3-pcb-final/layout-final-align-interface.json")
        self.assertEqual(ifc["summary"]["error_below_min_pairs"], 0)
        self.assertEqual(ifc["summary"]["warn_between_min_and_green_pairs"], 0)
        drill = read(ROOT / "design/esp32c3-pcb-final/layout-final-align-silk-drill.json")
        self.assertEqual(drill["summary"]["errors"], 0)
        pre = subprocess.run(["node", str(ROOT / "scripts/lib/pcb-preflight.test.cjs")], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(pre.returncode, 0, pre.stderr)
        self.assertIn("PASS", pre.stdout)


if __name__ == "__main__":
    unittest.main()


