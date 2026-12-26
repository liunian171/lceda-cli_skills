"""㉓ 作用域收窄（簇边界）+ 连接器口径 + 长线横穿（2026-12-26 用户确认的三项）。

背景：H750 驱动板按 skill 执行时，把连接器 J1.1 与 F1.1 用一根实线沿页顶 y=750
横穿全页连起来，使连接器与主电路直连。根因有三：
  A. ㉓ 的机检没有「簇」边界，作用域被放大到整页，于是强制连接器与主电路连树；
  B. 条文里没有任何一条禁止「拉长线横穿」；
  C. 我把 netflag 与可见 Name 标签混在一个计数器里，两个同名标签也会被豁免，
     放过了 ㉓ 明禁的「同名短桩标签冒充共享网」。
本文件对应三项修复的回归。
"""
import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "sch_page_rules_zone", ROOT / "scripts/audit/schematic-page-rules-audit.py")
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)


def comp(ref, pins):
    return {"ref": ref, "x": pins[0][1], "y": pins[0][2],
            "pins": [{"n": n, "x": x, "y": y, "nc": False} for n, x, y in pins]}


def run(components, netmap, groups=None, flags=None):
    pg = {"tag": "P2", "name": "P2", "counts": {"realComponents": len(components)},
          "components": components, "netflags": flags or [], "wireGroups": groups or [],
          "labels": [], "texts": [], "rawComponents": []}
    au = mod.Audit()
    mod.audit_page(pg, netmap, au)
    return au.findings


def rules(findings):
    out = {}
    for f in findings:
        out.setdefault(f["rule"], []).append(f)
    return out


def stub(net, pin_xy, flag_xy=None, label=None):
    """一根从引脚到旗标/空端的桩线；flag_xy 存在时末端挂同网旗标。"""
    g = {"id": f"g{abs(hash((net, pin_xy, flag_xy, label))) % 10 ** 8}",
         "net": net, "segments": [[pin_xy[0], pin_xy[1],
                                   (flag_xy or (pin_xy[0] - 40, pin_xy[1]))[0],
                                   (flag_xy or (pin_xy[0] - 40, pin_xy[1]))[1]]],
         "labels": []}
    if label:
        g["labels"] = [{"text": label, "visible": True, "x": g["segments"][0][2],
                        "y": g["segments"][0][3]}]
    return g


class ClusterScopeTest(unittest.TestCase):
    """A：同簇（距离 <= CLUSTER_RADIUS）才强制连树。"""

    def test_close_pins_without_connection_is_error(self):
        comps = [comp("U1", [("1", 100, 200)]), comp("U2", [("1", 150, 200)])]
        r = rules(run(comps, {"SIG": ["U1.1", "U2.1"]}))
        self.assertIn("LOCAL_NET_NOT_SHARED_TREE", r)
        self.assertEqual(r["LOCAL_NET_NOT_SHARED_TREE"][0]["severity"], "error")
        self.assertIn("同簇", r["LOCAL_NET_NOT_SHARED_TREE"][0]["detail"])

    def test_far_pins_are_not_forced_to_connect(self):
        # 曼哈顿 300 > CLUSTER_RADIUS(120) → 跨簇，不强制
        comps = [comp("U1", [("1", 100, 200)]), comp("U2", [("1", 400, 200)])]
        r = rules(run(comps, {"SIG": ["U1.1", "U2.1"]}))
        self.assertNotIn("LOCAL_NET_NOT_SHARED_TREE", r)

    def test_close_pins_wired_together_is_ok(self):
        comps = [comp("U1", [("1", 100, 200)]), comp("U2", [("1", 150, 200)])]
        groups = [{"id": "g", "net": "SIG", "segments": [[100, 200, 150, 200]], "labels": []}]
        r = rules(run(comps, {"SIG": ["U1.1", "U2.1"]}, groups=groups))
        self.assertNotIn("LOCAL_NET_NOT_SHARED_TREE", r)


class FlagVersusLabelTest(unittest.TestCase):
    """C：拆开 flag_cnt / label_cnt，特殊网不得用可见标签冒充旗标分发。"""

    def test_power_net_with_only_two_labels_is_error(self):
        comps = [comp("U1", [("1", 100, 200)]), comp("U2", [("1", 300, 200)])]
        groups = [stub("GND", (100, 200), label="GND"), stub("GND", (300, 200), label="GND")]
        r = rules(run(comps, {"GND": ["U1.1", "U2.1"]}, groups=groups))
        self.assertIn("LOCAL_NET_NOT_SHARED_TREE", r)
        f = r["LOCAL_NET_NOT_SHARED_TREE"][0]
        self.assertEqual(f["severity"], "error")
        self.assertIn("特殊网须用 netflag", f["detail"])
        self.assertIn("flags=0", f["detail"])
        self.assertIn("labels=2", f["detail"])

    def test_power_net_with_flag_stubs_is_ok(self):
        comps = [comp("U1", [("1", 100, 200)]), comp("U2", [("1", 300, 200)])]
        groups = [stub("GND", (100, 200), flag_xy=(60, 200)),
                  stub("GND", (300, 200), flag_xy=(260, 200))]
        flags = [{"net": "GND", "x": 60, "y": 200, "rot": 0},
                 {"net": "GND", "x": 260, "y": 200, "rot": 0}]
        r = rules(run(comps, {"GND": ["U1.1", "U2.1"]}, groups=groups, flags=flags))
        self.assertNotIn("LOCAL_NET_NOT_SHARED_TREE", r)

    def test_signal_net_with_two_labels_is_ok(self):
        # UNO R3 的 USB_DN 就是这样画的：信号网允许标签跨簇
        comps = [comp("U1", [("1", 100, 200)]), comp("U2", [("1", 300, 200)])]
        groups = [stub("USB_DN", (100, 200), label="USB_DN"),
                  stub("USB_DN", (300, 200), label="USB_DN")]
        r = rules(run(comps, {"USB_DN": ["U1.1", "U2.1"]}, groups=groups))
        self.assertNotIn("LOCAL_NET_NOT_SHARED_TREE", r)


class ConnectorExemptionTest(unittest.TestCase):
    """连接器脚不受 ㉓ 同簇连树约束。"""

    def test_connector_pin_not_forced_into_tree(self):
        comps = [comp("J1", [("1", 100, 200)]), comp("U1", [("1", 150, 200)])]
        r = rules(run(comps, {"SIG": ["J1.1", "U1.1"]}))
        self.assertNotIn("LOCAL_NET_NOT_SHARED_TREE", r)

    def test_is_connector_prefixes(self):
        for ref in ("J1", "J_XT30", "J_ESTOP", "CN2", "USB1", "XT30", "DC1", "JP1"):
            self.assertTrue(mod.is_connector(ref), ref)
        for ref in ("R1", "U2", "C3", "F1", "Q_PWR", "LED1", "Y1", "D1", "TP1", "SW_ON"):
            self.assertFalse(mod.is_connector(ref), ref)


class LongWireTest(unittest.TestCase):
    """B：长线横穿功能区；含连接器脚升 error。"""

    def _tree(self, net, segs, ref, pin_xy):
        return ([comp(ref, [("1", pin_xy[0], pin_xy[1])])],
                {"SIG": [f"{ref}.1"]},
                [{"id": "tree0123abcd", "net": "SIG", "segments": segs, "labels": []}])

    def test_long_wire_with_connector_is_error(self):
        comps, netmap, groups = self._tree("SIG", [[100, 200, 100, 900]], "J1", (100, 200))
        r = rules(run(comps, netmap, groups=groups))
        self.assertIn("LONG_WIRE_SPANS_ZONE", r)
        f = r["LONG_WIRE_SPANS_ZONE"][0]
        self.assertEqual(f["severity"], "error")
        self.assertIn("连接器", f["detail"])
        self.assertIn("700", f["detail"])

    def test_long_wire_without_connector_is_warn(self):
        comps, netmap, groups = self._tree("SIG", [[100, 200, 100, 900]], "U1", (100, 200))
        r = rules(run(comps, netmap, groups=groups))
        self.assertIn("LONG_WIRE_SPANS_ZONE", r)
        self.assertEqual(r["LONG_WIRE_SPANS_ZONE"][0]["severity"], "warn")

    def test_short_wire_is_silent(self):
        comps, netmap, groups = self._tree("SIG", [[100, 200, 140, 200]], "U1", (100, 200))
        r = rules(run(comps, netmap, groups=groups))
        self.assertNotIn("LONG_WIRE_SPANS_ZONE", r)

    def test_threshold_boundary(self):
        comps, netmap, groups = self._tree("SIG", [[100, 200, 500, 200]], "U1", (100, 200))
        self.assertNotIn("LONG_WIRE_SPANS_ZONE", rules(run(comps, netmap, groups=groups)))
        comps, netmap, groups = self._tree("SIG", [[100, 200, 501, 200]], "U1", (100, 200))
        self.assertIn("LONG_WIRE_SPANS_ZONE", rules(run(comps, netmap, groups=groups)))

    def test_h750_incident_reproduction(self):
        """复刻事故：VBAT_IN 同树含 J1.1 与 F1.1，并有 590 长段。"""
        comps = [comp("J1", [("1", 920, 700)]),
                 comp("F1", [("1", 840, 700)]),
                 comp("R_PU", [("1", 230, 640)])]
        groups = [{"id": "284922bfa54206ab", "net": "VBAT_IN", "labels": [],
                   "segments": [[920, 700, 880, 700], [880, 700, 880, 750],
                                [880, 750, 290, 750], [290, 750, 230, 750],
                                [290, 750, 290, 690], [230, 750, 230, 640],
                                [880, 700, 840, 700]]}]
        flags = [{"net": "VBAT_IN", "x": 110, "y": 690, "rot": 0}]
        r = rules(run(comps, {"VBAT_IN": ["J1.1", "F1.1", "R_PU.1"]}, groups=groups, flags=flags))
        self.assertIn("LONG_WIRE_SPANS_ZONE", r)
        f = r["LONG_WIRE_SPANS_ZONE"][0]
        self.assertEqual(f["severity"], "error")
        self.assertIn("590", f["detail"])
        self.assertIn("J1", f["detail"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
