import copy
import importlib.util
import math
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("pcb_route_chamfer_plan", ROOT / "scripts/fix/pcb-route-chamfer-plan.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def line(i, x1, y1, x2, y2, net="N", layer=1, w=0.2):
    return {"id": i, "net": net, "layer": layer, "x1": x1, "y1": y1, "x2": x2, "y2": y2, "w": w}


class ChamferPlanTest(unittest.TestCase):
    def setUp(self):
        self.geo = {"lines": [
            line("a", 0, 0, 10, 0), line("b", 10, 0, 10, 10),
            line("c", 30, 10, 20, 10), line("d", 20, 10, 25, 20),
            line("u", 40, 0, 50, 0),
        ]}
        self.audit = {"errors": [
            {"code": "ROUTE_SHARP_LINE_CORNER", "detail": {"net": "N", "layer": 1, "x": 10, "y": 0, "turnDeg": 90, "ids": ["a", "b"]}},
            {"code": "ROUTE_SHARP_LINE_CORNER", "detail": {"net": "N", "layer": 1, "x": 20, "y": 10, "turnDeg": 66.04, "ids": ["c", "d"]}},
        ]}

    def test_any_angle_degree_two_corners_replace_only_adjacent_lines(self):
        before = copy.deepcopy(self.geo)
        plan = mod.plan_chamfer(self.geo, self.audit, cap_mm=0.25)
        self.assertEqual(plan["schema"], "pcb-route-chamfer-plan/v1")
        self.assertEqual(plan["sharpCorners"], 2)
        self.assertEqual(plan["replacedCount"], 4)
        self.assertEqual(plan["addedCount"], 2)
        self.assertEqual(plan["afterLineCount"], 7)  # 5 original + 2 diagonals
        self.assertEqual(plan["sourceGeometry"], "")
        self.assertEqual(self.geo, before)  # pure function: inputs not mutated
        by_old = {x["oldId"]: x for x in plan["replaced"]}
        self.assertNotIn("u", by_old)
        self.assertAlmostEqual(by_old["a"]["x2"], 9.75)
        self.assertAlmostEqual(by_old["b"]["y1"], 0.25)
        # acute turn accepted, no old "turn must be 90" rejection
        self.assertAlmostEqual(by_old["c"]["x2"], 20.25)
        self.assertLess(by_old["d"]["x1"], 20.25)
        self.assertAlmostEqual(plan["corners"][1]["turnDeg"], 66.04)
        for add in plan["added"]:
            self.assertEqual(add["net"], "N")
            self.assertEqual(add["layer"], 1)
            self.assertAlmostEqual(add["w"], 0.2)
            self.assertGreater(math.hypot(add["x2"] - add["x1"], add["y2"] - add["y1"]), 0)
            self.assertLess(math.hypot(add["x2"] - add["x1"], add["y2"] - add["y1"]), 0.5)

    def test_zero_corners_is_identity_plan(self):
        plan = mod.plan_chamfer(self.geo, {"errors": []}, 0.25)
        self.assertEqual((plan["sharpCorners"], plan["replacedCount"], plan["addedCount"]), (0, 0, 0))
        self.assertEqual(plan["afterLineCount"], len(self.geo["lines"]))
        self.assertEqual(plan["replaced"], [])
        self.assertEqual(plan["added"], [])

    def test_shared_net_layer_width_and_endpoint_validation(self):
        bad = copy.deepcopy(self.geo)
        bad["lines"][1]["net"] = "OTHER"
        with self.assertRaises(ValueError):
            mod.plan_chamfer(bad, self.audit, 0.25)
        missing = {"errors": [{"code": "ROUTE_SHARP_LINE_CORNER", "detail": {"net": "N", "layer": 1, "x": 10, "y": 3, "ids": ["a", "b"]}}]}
        with self.assertRaises(ValueError):
            mod.plan_chamfer(self.geo, missing, 0.25)


if __name__ == "__main__":
    unittest.main()
