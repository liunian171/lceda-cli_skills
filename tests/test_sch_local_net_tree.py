import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("sch_page_rules_lnt", ROOT / "scripts/audit/schematic-page-rules-audit.py")
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)


def page(components, flags=None, groups=None):
    return {
        "tag": "P1", "name": "P1", "counts": {"realComponents": len(components)},
        "components": components, "netflags": flags or [], "wireGroups": groups or [],
        "labels": [], "texts": [], "rawComponents": [],
    }


def comp(ref, pins):
    return {"ref": ref, "x": pins[0][1], "y": pins[0][2],
            "pins": [{"n": n, "x": x, "y": y, "nc": False} for n, x, y in pins]}


def run(pg, netmap):
    au = mod.Audit()
    mod.audit_page(pg, netmap, au)
    return {f["rule"]: f for f in au.findings}


class LocalNetTreeTest(unittest.TestCase):
    """UNO R3 实测：标签分段连接是合法画法，不得判成断网。"""

    def setUp(self):
        # U1.1 与 U2.3 同网 USB_DN，各自拉一根短线到空端
        # 2026-12-26 作用域收窄后：两脚必须落在同一簇（曼哈顿 <= 120）才会判「未连」，
        # 故这里用 (100,200)/(150,200)；跨簇场景见 test_sch_zone_connector.py。
        self.comps = [comp("U1", [("1", 100, 200)]), comp("U2", [("3", 150, 200)])]
        self.netmap = {"USB_DN": ["U1.1", "U2.3"]}

    def test_two_visible_labels_exempt(self):
        groups = [
            {"net": "USB_DN", "segments": [[100, 200, 140, 200]],
             "labels": [{"text": "USB_DN", "visible": True, "x": 145, "y": 200}]},
            {"net": "USB_DN", "segments": [[150, 200, 190, 200]],
             "labels": [{"text": "USB_DN", "visible": True, "x": 195, "y": 200}]},
        ]
        r = run(page(self.comps, groups=groups), self.netmap)
        self.assertNotIn("LOCAL_NET_NOT_SHARED_TREE", r)

    def test_two_flags_exempt(self):
        flags = [{"net": "USB_DN", "x": 90, "y": 200, "rot": 0},
                 {"net": "USB_DN", "x": 160, "y": 200, "rot": 0}]
        r = run(page(self.comps, flags=flags), self.netmap)
        self.assertNotIn("LOCAL_NET_NOT_SHARED_TREE", r)

    def test_no_visual_connection_still_error(self):
        r = run(page(self.comps), self.netmap)
        self.assertIn("LOCAL_NET_NOT_SHARED_TREE", r)
        self.assertEqual(r["LOCAL_NET_NOT_SHARED_TREE"]["severity"], "error")

    def test_single_label_not_enough(self):
        groups = [{"net": "USB_DN", "segments": [[100, 200, 140, 200]],
                   "labels": [{"text": "USB_DN", "visible": True, "x": 145, "y": 200}]}]
        r = run(page(self.comps, groups=groups), self.netmap)
        self.assertIn("LOCAL_NET_NOT_SHARED_TREE", r)


if __name__ == "__main__":
    unittest.main(verbosity=2)
