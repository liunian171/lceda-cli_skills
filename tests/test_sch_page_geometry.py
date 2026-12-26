"""UNO R3 实测暴露的三处判据缺陷的回归测试（2026-12-26）。

1. 「树里含几个脚」必须用全部线段端点——CH_V3 的 C1.1 位于分叉点，只看叶子会漏。
2. 去耦/负载电容的目标是「同网最近的非电容器件」——晶振负载电容该贴 Y1，不是贴 MCU。
3. SINGLE_PIN_FLAG_* 的 detail 必须带引脚位号与旗标坐标，否则报告无法指认位置。
"""
import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "sch_page_rules_geo", ROOT / "scripts/audit/schematic-page-rules-audit.py")
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)


def comp(ref, pins):
    pts = [(n, x, y) for n, x, y in pins]
    return {"ref": ref, "x": pts[0][1], "y": pts[0][2],
            "pins": [{"n": n, "x": x, "y": y, "nc": False} for n, x, y in pins]}


def run(components, netmap, groups=None, flags=None):
    pg = {"tag": "P1", "name": "P1", "counts": {"realComponents": len(components)},
          "components": components, "netflags": flags or [], "wireGroups": groups or [],
          "labels": [], "texts": [], "rawComponents": []}
    au = mod.Audit()
    mod.audit_page(pg, netmap, au)
    return au.findings


class TreeWithBranchPinTest(unittest.TestCase):
    """CH_V3 复刻：C1.1 在两段的公共端点上（分叉点），仍是同一棵树里的第 2 个脚。"""

    def test_branch_pin_counts_as_second_pin(self):
        comps = [comp("C1", [("1", 665, 295), ("2", 665, 255)]),
                 comp("U2", [("4", 790, 295)])]
        groups = [{"net": "CH_V3", "id": "g",
                   "segments": [[790, 295, 665, 295], [665, 295, 640, 295], [640, 320, 640, 295]],
                   "labels": [{"text": "CH_V3", "visible": True, "x": 640, "y": 320}]}]
        findings = run(comps, {"CH_V3": ["C1.1", "U2.4"]}, groups=groups)
        rules = {f["rule"] for f in findings}
        self.assertNotIn("LOCAL_NET_NOT_SHARED_TREE", rules)

    def test_single_pin_tree_still_reported(self):
        comps = [comp("C1", [("1", 665, 295)]), comp("U2", [("4", 790, 295)])]
        groups = [{"net": "N1", "id": "g", "segments": [[790, 295, 665, 295]], "labels": []}]
        findings = run(comps, {"N1": ["C1.1", "U2.4"]}, groups=groups)
        # 一根线确实连了两个脚 → 有树，不报
        self.assertNotIn("LOCAL_NET_NOT_SHARED_TREE", {f["rule"] for f in findings})


class DecouplingTargetTest(unittest.TestCase):
    """晶振负载电容贴近晶振（非 C 器件），不应判「离目标过远」。"""

    def test_crystal_cap_near_crystal_ok(self):
        comps = [comp("C3", [("1", 100, 100), ("2", 100, 80)]),
                 comp("Y1", [("1", 150, 100), ("2", 150, 80)]),
                 comp("U1", [("7", 625, 100)])]
        netmap = {"XTAL1": ["C3.1", "Y1.1", "U1.7"]}
        findings = run(comps, netmap)
        self.assertNotIn("DECOUPLING_CAP_TOO_FAR", {f["rule"] for f in findings})

    def test_cap_far_from_any_device_reported(self):
        comps = [comp("C3", [("1", 100, 100)]), comp("Y1", [("1", 400, 100)])]
        netmap = {"XTAL1": ["C3.1", "Y1.1"]}
        findings = run(comps, netmap)
        hit = [f for f in findings if f["rule"] == "DECOUPLING_CAP_TOO_FAR"]
        self.assertTrue(hit)
        self.assertIn("manhattan=300", hit[0]["detail"])

    def test_other_caps_are_not_targets(self):
        # 目标排除 C*：两颗电容互相靠近不算「就近服务」
        comps = [comp("C6", [("1", 100, 100)]), comp("C11", [("1", 110, 100)]),
                 comp("U2", [("16", 300, 100)])]
        netmap = {"+5V": ["C6.1", "C11.1", "U2.16"]}
        findings = run(comps, netmap)
        hit = [f for f in findings if f["rule"] == "DECOUPLING_CAP_TOO_FAR"]
        self.assertTrue(hit, "C6 到 U2.16 曼哈顿 200 > 120，应报")
        self.assertIn("C6.1", hit[0]["detail"])


class FoldedFlagDetailTest(unittest.TestCase):
    """detail 必须能指认：引脚位号 + 引脚坐标 + 旗标坐标。"""

    def _one(self, segs, flag_xy, pin_xy):
        comps = [comp("R4", [("2", pin_xy[0], pin_xy[1])])]
        groups = [{"net": "GND", "id": "g", "segments": segs, "labels": []}]
        flags = [{"net": "GND", "x": flag_xy[0], "y": flag_xy[1], "rot": 0}]
        return run(comps, {"GND": ["R4.2"]}, groups=groups, flags=flags)

    def test_folded_detail_has_ref_and_coords(self):
        findings = self._one([[180, 240, 180, 255], [180, 255, 140, 255]], (140, 255), (180, 240))
        hit = [f for f in findings if f["rule"] == "SINGLE_PIN_FLAG_FOLDED"]
        self.assertTrue(hit)
        d = hit[0]["detail"]
        self.assertIn("R4.2", d)
        self.assertIn("(180,240)", d)
        self.assertIn("140,255", d)
        self.assertIn("segs=2", d)

    def test_folded_is_info_and_does_not_fail(self):
        # 用户 2026-12-26：折线常用于避让/防重叠，属正当可读性手段 → info 不阻断
        findings = self._one([[180, 240, 180, 255], [180, 255, 140, 255]], (140, 255), (180, 240))
        hit = [f for f in findings if f["rule"] == "SINGLE_PIN_FLAG_FOLDED"]
        self.assertEqual(hit[0]["severity"], "info")


if __name__ == "__main__":
    unittest.main(verbosity=2)
