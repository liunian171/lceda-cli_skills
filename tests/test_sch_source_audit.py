#!/usr/bin/env python3
"""SCH-BX（分区框）/ SCH-WR-STYLE（导线样式）源记录审计的测试。

真实样本见 design/h750-dual-board/evidence/L225-p{1,2}-source.txt
（两页 RECT=0，是本轮 SCH-BX-01 的实测依据）。
"""
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("sch_source_audit", ROOT / "scripts/audit/sch-source-audit.py")
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

FIX = ROOT / "tests/fixtures/sch_source"
CLEAN = FIX / "clean.txt"
DEFECT = FIX / "defect.txt"
REAL = ROOT / "design/h750-dual-board/evidence/L225-p2-source.txt"
TMP = Path(tempfile.mkdtemp(prefix="sch_source_"))


def run(path):
    return mod.audit(mod.load_source(str(path)))


def rules(res):
    out = {}
    for v in res["violations"]:
        out.setdefault(v["rule"], []).append(v)
    return out


class ParseTest(unittest.TestCase):
    def test_clean_record_counts(self):
        res = run(CLEAN)
        c = res["counts"]
        self.assertEqual(c["badLines"], 0)
        self.assertEqual(c["rects"], 3)
        self.assertEqual(c["components"], 2)
        self.assertEqual(c["lines"], 2)
        self.assertEqual(c["records"].get("RECT"), 3)

    def test_bad_lines_are_counted_not_fatal(self):
        p = TMP / "bad.txt"
        p.write_text('{"type":"RECT","id":"r1"}||{"x":0,"y":0,"w":10,"h":10}|\nnot a record\n', encoding="utf-8")
        res = mod.audit(mod.load_source(str(p)))
        self.assertGreaterEqual(res["counts"]["badLines"], 1)

    def test_json_envelope_is_unwrapped(self):
        text = CLEAN.read_text(encoding="utf-8")
        p = TMP / "env.json"
        p.write_text(json.dumps({"ok": True, "value": text}), encoding="utf-8")
        res = mod.audit(mod.load_source(str(p)))
        self.assertEqual(res["counts"]["rects"], 3)

    def test_designator_join(self):
        recs, _ = mod.parse_records(mod.load_source(str(CLEAN)))
        refs = mod.build_refs(recs.get("ATTR") or [])
        self.assertEqual(refs, {"c1": "U1", "c2": "R1"})

    def test_rect_box_supports_real_dot_fields(self):
        # 真实字段（evidence/rect-sample.json 实测）：dotX1/dotX2/dotY1/dotY2
        r = {"dotX1": 1135, "dotY1": -910, "dotX2": 1265, "dotY2": -835}
        self.assertEqual(mod.rect_box(r), (1135, -910, 1265, -835))

    def test_rect_box_keeps_legacy_fields(self):
        self.assertEqual(mod.rect_box({"x": 0, "y": 0, "w": 10, "h": 20}), (0, 0, 10, 20))
        self.assertEqual(mod.rect_box({"startX": 5, "startY": 5, "endX": 1, "endY": 2}), (1, 2, 5, 5))


class CleanFixtureTest(unittest.TestCase):
    def setUp(self):
        self.res = run(CLEAN)

    def test_no_violation(self):
        self.assertEqual(self.res["violations"], [], rules(self.res))
        self.assertTrue(self.res["ok"])

    def test_styled_lines_zero(self):
        self.assertEqual(self.res["counts"]["styledLines"], 0)


class DefectFixtureTest(unittest.TestCase):
    def setUp(self):
        self.res = run(DEFECT)
        self.r = rules(self.res)

    def test_rect_count_within_range_so_no_bx01(self):
        self.assertNotIn("SCH-BX-01", self.r)

    def test_style_mismatch_is_warn(self):
        self.assertIn("SCH-BX-02", self.r)
        self.assertEqual(self.r["SCH-BX-02"][0]["severity"], "warn")
        joined = " ".join(self.r["SCH-BX-02"][0]["items"])
        self.assertIn("strokeColor", joined)
        self.assertIn("radiusX", joined)

    def test_component_outside_frame_is_error(self):
        self.assertIn("SCH-BX-03", self.r)
        self.assertEqual(self.r["SCH-BX-03"][0]["severity"], "error")
        self.assertIn("X9@(500,-500)", " ".join(self.r["SCH-BX-03"][0]["items"]))

    def test_frame_outside_drawing_border_is_error(self):
        self.assertIn("SCH-BX-05", self.r)
        self.assertEqual(self.r["SCH-BX-05"][0]["severity"], "error")
        joined = " ".join(self.r["SCH-BX-05"][0]["items"])
        self.assertIn("右越界", joined)
        self.assertIn("下越界", joined)  # 源坐标 y 向下为负：-910 越过下边界 -825

    def test_frame_gap_too_small(self):
        self.assertIn("SCH-BX-04", self.r)
        self.assertIn("间距 5", " ".join(self.r["SCH-BX-04"][0]["items"]))

    def test_styled_line_reported_as_info(self):
        self.assertIn("SCH-WR-STYLE-01", self.r)
        self.assertEqual(self.r["SCH-WR-STYLE-01"][0]["severity"], "info")

    def test_not_ok_due_to_error(self):
        self.assertFalse(self.res["ok"])


@unittest.skipUnless(REAL.exists(), "真实源记录导出不在仓库内")
class RealSourceRegressionTest(unittest.TestCase):
    def setUp(self):
        self.res = run(REAL)
        self.r = rules(self.res)

    def test_no_rects_is_error(self):
        self.assertEqual(self.res["counts"]["rects"], 0)
        self.assertIn("SCH-BX-01", self.r)
        self.assertEqual(self.r["SCH-BX-01"][0]["severity"], "error")

    def test_all_lines_default_style(self):
        self.assertEqual(self.res["counts"]["styledLines"], 0)
        self.assertNotIn("SCH-WR-STYLE-01", self.r)

    def test_parser_handles_every_line(self):
        self.assertEqual(self.res["counts"]["badLines"], 0)
        self.assertEqual(self.res["counts"]["components"], 29)

    def test_rect_style_check_marked_unverifiable(self):
        # 没有 RECT 样本时不得假装判过样式
        ids = {u["rule"] for u in self.res["unverifiable"]}
        self.assertIn("SCH-WR-STYLE-01(电源归属)", ids)


SAMPLE = ROOT / "design/h750-dual-board/evidence/rect-sample.json"


@unittest.skipUnless(SAMPLE.exists(), "真实 RECT 样本不在仓库内")
class RealRectSampleTest(unittest.TestCase):
    """实测样本：用户按规范颜色/虚线画的框，但圆角 0、数量 1、且落在图框外。"""

    def setUp(self):
        self.res = run(SAMPLE)
        self.r = rules(self.res)

    def test_rect_parsed_from_dot_fields(self):
        self.assertEqual(self.res["counts"]["rects"], 1)

    def test_single_frame_below_minimum(self):
        self.assertIn("SCH-BX-01", self.r)
        self.assertIn("少于下限", self.r["SCH-BX-01"][0]["message"])

    def test_style_only_radius_mismatch(self):
        joined = " ".join(self.r["SCH-BX-02"][0]["items"])
        self.assertIn("radiusX=0", joined)
        # 颜色/线型/宽度/填充都合格，不应出现在违规里
        self.assertNotIn("strokeColor", joined)
        self.assertNotIn("strokeStyle", joined)
        self.assertNotIn("strokeWidth", joined)

    def test_frame_outside_border(self):
        self.assertIn("SCH-BX-05", self.r)
        joined = " ".join(self.r["SCH-BX-05"][0]["items"])
        self.assertIn("右越界", joined)
        self.assertIn("下越界", joined)  # 源坐标 y 向下为负：-910 越过下边界 -825

    def test_bx03_skipped_when_partition_incomplete(self):
        # 只有 1 个框时不判器件归属，避免 41 条噪音
        self.assertNotIn("SCH-BX-03", self.r)


class ExitCodeTest(unittest.TestCase):
    def test_exit_codes(self):
        self.assertEqual(mod.main(["--source", str(CLEAN), "--quiet"]), 0)
        self.assertEqual(mod.main(["--source", str(DEFECT), "--quiet"]), 1)
        self.assertEqual(mod.main(["--source", str(CLEAN), "--quiet", "--strict"]), 0)
        self.assertEqual(mod.main(["--source", str(FIX / "missing.txt"), "--quiet"]), 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
