import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("sch_frame_check", ROOT / "scripts/audit/sch-frame-check.py")
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

FIX = ROOT / "tests/fixtures/sch_frame"
CLEAN = FIX / "clean.json"
DEFECT = FIX / "defect.json"


def by_rule(res):
    out = {}
    for v in res["violations"]:
        out.setdefault(v["rule"], 0)
        out[v["rule"]] += v["count"]
    return out


def brief(pages, page_order=None):
    return {
        "schema": "schematic-brief/v1",
        "project": {"friendlyName": "inline"},
        "generatedAt": "2026-12-26T00:00:00.000Z",
        "pageOrder": page_order or [{"tag": p["tag"], "name": p["name"]} for p in pages],
        "pages": pages,
    }


def page(tag="P1", name="1_PWR", tb=True, comps=None, flags=None, wires=None,
         labels=None, counts=None, sheet=None):
    raw = [sheet] if sheet else [{"id": "s", "componentType": "sheet", "x": 0, "y": 0, "rot": 0}]
    return {
        "tag": tag, "name": name, "showTitleBlock": tb,
        "counts": counts or {"realComponents": len(comps or []) or 1},
        "components": comps or [], "netflags": flags or [],
        "wireGroups": wires or [], "labels": labels or [], "texts": [],
        "rawComponents": raw,
    }


def run_inline(pages, tmpdir=None, tag="t"):
    d = Path(tmpdir or tempfile.mkdtemp(prefix="sch_frame_"))
    d.mkdir(parents=True, exist_ok=True)
    p = d / f"brief_{tag}.json"
    p.write_text(json.dumps(brief(pages), ensure_ascii=False), encoding="utf-8")
    return mod.check_brief(str(p))


TMP = Path(tempfile.mkdtemp(prefix="sch_frame_tmp_"))
REAL = ROOT / "design/h750-dual-board/evidence/L225d-p2-brief-detail.json"


class CleanFixtureTest(unittest.TestCase):
    def setUp(self):
        self.res = mod.check_brief(str(CLEAN))

    def test_clean_has_no_violation(self):
        self.assertEqual(self.res["violations"], [], f"干净夹具不应有违规: {by_rule(self.res)}")
        self.assertTrue(self.res["ok"])

    def test_hidden_label_in_title_block_is_ignored(self):
        # clean.json 里 GND@(850,175) 是 visible=false，必须不触发 SCH-SH-03
        self.assertNotIn("SCH-SH-03", by_rule(self.res))

    def test_schema_and_meta(self):
        self.assertEqual(self.res["schema"], "lceda-sch-frame-check/v1")
        self.assertEqual(self.res["meta"]["frame"]["w"], 1170)
        self.assertEqual(self.res["meta"]["frame"]["h"], 825)
        self.assertIn("unverifiable", self.res)
        self.assertTrue(any(u["rule"].startswith("SCH-BX") for u in self.res["unverifiable"]))


class DefectFixtureTest(unittest.TestCase):
    def setUp(self):
        self.res = mod.check_brief(str(DEFECT))
        self.r = by_rule(self.res)

    def test_each_rule_fires_expected_count(self):
        self.assertEqual(self.r.get("SCH-SH-01"), 1)  # P2 图框 x=5 不在原点
        self.assertEqual(self.r.get("SCH-SH-02"), 1)  # X1 在 x=1200
        self.assertEqual(self.r.get("SCH-SH-03"), 3)  # 可见模板标签 + 注入导线端点 + 导线穿越
        self.assertEqual(self.r.get("SCH-SH-04"), 1)  # P2 页名 "电源入口"
        self.assertEqual(self.r.get("SCH-SH-05"), 1)  # P2 空页
        self.assertEqual(self.r.get("SCH-SH-06"), 1)  # P2 标题栏隐藏

    def test_not_ok_when_error_present(self):
        self.assertFalse(self.res["ok"])

    def test_segment_crossing_detected(self):
        items = [i for v in self.res["violations"] if v["rule"] == "SCH-SH-03" for i in v["items"]]
        self.assertTrue(any(i.startswith("seg:INJ") for i in items), items)

    def test_title_block_hidden_skips_rule(self):
        # 标题栏隐藏时该区域是自由空间 → SCH-SH-03 整条跳过，只留 SCH-SH-06 提示
        sev = {v["page"]: v["severity"] for v in self.res["violations"] if v["rule"] == "SCH-SH-03"}
        self.assertEqual(sev.get("P1"), "error")
        self.assertNotIn("P2", sev)


class UnitRuleTest(unittest.TestCase):
    def test_seg_hits_rect_crossing_and_inside(self):
        self.assertTrue(mod.seg_hits_rect(200, 100, 900, 100, mod.TB_X, mod.TB_Y))
        self.assertFalse(mod.seg_hits_rect(100, 500, 200, 500, mod.TB_X, mod.TB_Y))
        self.assertTrue(mod.seg_hits_rect(600, 150, 600, 900, mod.TB_X, mod.TB_Y))

    def test_sheet_missing_is_error(self):
        res = run_inline([page(sheet=None) | {"rawComponents": []}], TMP, "sheet")
        self.assertIn("SCH-SH-01", by_rule(res))

    def test_sheet_rotated_is_error(self):
        res = run_inline([page(sheet={"id": "s", "componentType": "sheet", "x": 0, "y": 0, "rot": 90})], TMP, "rot")
        self.assertIn("SCH-SH-01", by_rule(res))

    def test_page_name_regex(self):
        ok = run_inline([page(name="2_PWR")], TMP, "name_ok")
        bad = run_inline([page(name="电源入口与保护")], TMP, "name_bad")
        self.assertNotIn("SCH-SH-04", by_rule(ok))
        self.assertIn("SCH-SH-04", by_rule(bad))

    def test_density_high_warns(self):
        comps = [{"ref": f"R{i}", "x": 200 + i, "y": 300, "pins": []} for i in range(51)]
        res = run_inline([page(comps=comps, counts={"realComponents": 51})], TMP, "dense")
        self.assertIn("SCH-SH-05", by_rule(res))

    def test_brief_without_schema_rejected(self):
        p = TMP / "_noschema.json"
        TMP.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({"pages": []}), encoding="utf-8")
        with self.assertRaises(ValueError):
            mod.check_brief(str(p))

    def test_main_exit_codes(self):
        self.assertEqual(mod.main(["--brief", str(CLEAN), "--quiet"]), 0)
        self.assertEqual(mod.main(["--brief", str(DEFECT), "--quiet"]), 1)
        self.assertEqual(mod.main(["--brief", str(CLEAN), "--quiet", "--strict"]), 0)
        self.assertEqual(mod.main(["--brief", str(str(FIX / "missing.json")), "--quiet"]), 2)


class TitleBlockAndMarginTest(unittest.TestCase):
    """2026-12-26 UNO R3 实测校准：标题栏隐藏=区域自由；ref 留白值只 warn。"""

    def _page(self, tb, labels=None, texts=None, comps=None):
        return {
            "tag": "P1", "name": "1_PWR", "showTitleBlock": tb,
            "counts": {"realComponents": len(comps or []) or 1},
            "components": comps or [], "netflags": [], "wireGroups": [],
            "labels": labels or [], "texts": texts or [],
            "rawComponents": [{"id": "s", "componentType": "sheet", "x": 0, "y": 0, "rot": 0}],
        }

    def test_hidden_title_block_skips_sch_sh_03(self):
        # 内容整片落在禁布区，但标题栏隐藏 → 不应报
        comp = {"ref": "J6", "x": 580, "y": 100, "pins": [{"n": "1", "x": 560, "y": 100}]}
        res = run_inline([self._page(False, comps=[comp])], TMP, "tb_hidden")
        self.assertNotIn("SCH-SH-03", by_rule(res))

    def test_visible_title_block_reports_sch_sh_03(self):
        comp = {"ref": "J6", "x": 580, "y": 100, "pins": [{"n": "1", "x": 560, "y": 100}]}
        res = run_inline([self._page(True, comps=[comp])], TMP, "tb_visible")
        self.assertIn("SCH-SH-03", by_rule(res))

    def test_texts_use_content_field(self):
        text = {"content": "1  USB-C 输入 · J1", "x": 580, "y": 120, "fontSize": 14}
        res = run_inline([self._page(True, texts=[text])], TMP, "texts_content")
        items = [i for v in res["violations"] if v["rule"] == "SCH-SH-03" for i in v["items"]]
        self.assertTrue(any("USB-C 输入" in i for i in items), items)

    def test_tight_margin_is_warn_not_error(self):
        # UNO R3 实测排版：页标题文字在 (30,795)，在图框内但不满足 ref 留白
        text = {"content": "Arduino UNO R3 最小系统板", "x": 30, "y": 795, "fontSize": 18}
        res = run_inline([self._page(True, texts=[text])], TMP, "margin")
        r = by_rule(res)
        self.assertNotIn("SCH-SH-02", r)
        self.assertIn("SCH-SH-07", r)
        sev = [v["severity"] for v in res["violations"] if v["rule"] == "SCH-SH-07"][0]
        self.assertEqual(sev, "warn")
        self.assertTrue(res["ok"])

    def test_out_of_frame_is_error(self):
        comp = {"ref": "X1", "x": 1200, "y": 400, "pins": []}
        res = run_inline([self._page(True, comps=[comp])], TMP, "outside")
        self.assertIn("SCH-SH-02", by_rule(res))
        self.assertFalse(res["ok"])


@unittest.skipUnless(REAL.exists(), "真实 H750 brief 证据不在仓库内")
class RealBriefRegressionTest(unittest.TestCase):
    """L-232 实测基线：图框/安全区 0 违规，禁布区仅 1 条未解析模板标签。"""

    def setUp(self):
        self.res = mod.check_brief(str(REAL))
        self.r = by_rule(self.res)

    def test_project_and_pages(self):
        self.assertEqual(self.res["project"], "H750驱动板")
        self.assertEqual([p["tag"] for p in self.res["pages"]], ["P1", "P2", "P3"])

    def test_frame_and_safe_area_clean(self):
        self.assertIsNone(self.r.get("SCH-SH-01"), self.r)
        self.assertIsNone(self.r.get("SCH-SH-02"), self.r)

    def test_hidden_title_block_means_no_title_block_violation(self):
        # 2026-12-26 语义修正：H750 的 P2/P3 标题栏隐藏 → 该区域自由，
        # 原先 L-232 报的 `={Manufacturer Part}`@(790,170) 不再是违规。
        self.assertIsNone(self.r.get("SCH-SH-03"),
                          "标题栏隐藏的页不应产生 SCH-SH-03")

    def test_hidden_gnf_labels_not_reported(self):
        items = [i for v in self.res["violations"] if v["rule"] == "SCH-SH-03" for i in v["items"]]
        self.assertFalse(any(i.startswith("label:GND@(850,175)") for i in items), items)

    def test_title_blocks_hidden_on_data_pages(self):
        hidden = [p["tag"] for p in self.res["pages"] if p["showTitleBlock"] is False]
        self.assertEqual(hidden, ["P2", "P3"])


if __name__ == "__main__":
    unittest.main()
