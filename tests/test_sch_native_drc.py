#!/usr/bin/env python3
"""SCH-DRC 原生 DRC 白名单化的行为测试（离线，纯内存）。

覆盖：白名单外=error、登记 zero 的仍报=error、登记 waived 的=info、缺数据=error、
以及「原生 DRC 是工程级、跨页必须去重」这条实测纪律。
"""
import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "sch_page_rules_audit_drc", ROOT / "scripts/audit/schematic-page-rules-audit.py")
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)


def page(tag, items=None, has_drc=True):
    pg = {"tag": tag, "name": tag, "counts": {"realComponents": 1}, "components": [],
          "netflags": [], "wireGroups": [], "labels": [], "texts": [], "rawComponents": []}
    if has_drc:
        pg["drc"] = {"total": len(items or []), "byType": {}, "items": items or []}
    return pg


def item(rule, prims=None, typ="warn"):
    return {"type": typ, "rule": rule, "prims": prims or ["$1"]}


def run(pages):
    au = mod.Audit()
    summary = mod.audit_native_drc(pages, au)
    by_rule = {}
    for f in au.findings:
        by_rule.setdefault(f["rule"], []).append(f)
    return au.findings, by_rule, summary


class NativeDrcPolicyTest(unittest.TestCase):
    def test_waived_rule_is_info_not_error(self):
        findings, by_rule, _ = run([page("P1", [item("SHOWDANDLING")])])
        self.assertIn("SCH-DRC-03", by_rule)
        self.assertEqual(by_rule["SCH-DRC-03"][0]["severity"], "info")
        self.assertEqual([f for f in findings if f["severity"] == "error"], [])

    def test_zero_rule_present_is_error(self):
        _, by_rule, _ = run([page("P1", [item("ATTRMATCHCODE", ["D1"], "error")])])
        self.assertIn("SCH-DRC-02", by_rule)
        self.assertEqual(by_rule["SCH-DRC-02"][0]["severity"], "error")

    def test_unknown_native_rule_is_error(self):
        _, by_rule, _ = run([page("P1", [item("SOMENEWRULE")])])
        self.assertIn("SCH-DRC-01", by_rule)
        self.assertIn("SOMENEWRULE", by_rule["SCH-DRC-01"][0]["detail"])

    def test_missing_drc_data_is_error(self):
        _, by_rule, summary = run([page("P1", has_drc=False)])
        self.assertIn("SCH-DRC-04", by_rule)
        self.assertIsNone(summary)

    def test_dedup_across_pages(self):
        # schematic-brief 会把工程级 DRC 复制到每一页；三页同样两项 → 只能各计 1 次
        same = [item("SHOWDANDLING", ["$1"]), item("SHOWDANDLING", ["$2"])]
        pages = [page("P1", same), page("P2", same), page("P3", same)]
        _, by_rule, summary = run(pages)
        self.assertEqual(len(by_rule.get("SCH-DRC-03", [])), 1)
        self.assertIn("x2", by_rule["SCH-DRC-03"][0]["detail"])
        self.assertEqual(summary, {"SHOWDANDLING": 2})

    def test_mixed_rules_all_classified(self):
        items = [item("SHOWDANDLING", ["$1"]), item("CHECKFLOATPIN", ["Q1.9"]),
                 item("WEIRD"), item("ATTRMATCHCODE", ["R1"])]
        _, by_rule, summary = run([page("P1", items)])
        self.assertEqual(set(by_rule), {"SCH-DRC-01", "SCH-DRC-02", "SCH-DRC-03"})
        self.assertEqual(summary, {"SHOWDANDLING": 1, "CHECKFLOATPIN": 1,
                                   "WEIRD": 1, "ATTRMATCHCODE": 1})

    def test_findings_are_project_level(self):
        _, by_rule, _ = run([page("P1", [item("SHOWDANDLING")])])
        self.assertEqual(by_rule["SCH-DRC-03"][0]["page"], "-")

    def test_real_brief_if_present(self):
        brief = ROOT / "design/h750-dual-board/evidence/L225d-p2-brief-detail.json"
        if not brief.exists():
            self.skipTest("真实 brief 不在仓库内")
        d = mod.load_brief(str(brief))
        au = mod.Audit()
        summary = mod.audit_native_drc(d.get("pages") or [], au)
        # 实测基线：只有 SHOWDANDLING 20 条（已豁免），不得出现 error 级
        self.assertEqual(summary, {"SHOWDANDLING": 20})
        self.assertEqual([f for f in au.findings if f["severity"] == "error"], [])


class PolicyMatchesTableTest(unittest.TestCase):
    def test_policy_values_are_known(self):
        for k, v in mod.NATIVE_DRC_POLICY.items():
            self.assertIn(v, ("zero", "waived"), f"{k}={v}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
