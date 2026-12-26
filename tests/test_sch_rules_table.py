#!/usr/bin/env python3
"""规则表一致性校验：rules/sch-rules.yaml ↔ 两个审计脚本 ↔ docs/sch-rules.md。

这张表是单一事实源，一旦脚本里增删规则而表没跟上（或反之），历史证据就不可比。
本测试把三者钉在一起：
  1. 结构与字段合法性；
  2. 表里的 ID 集合 == 脚本内置的 ID 集合（按 group 分派到对应脚本）；
  3. 表里的 severity == 脚本实际的 warn 判定（防表说 error、脚本当 warn）；
  4. docs/sch-rules.md 里提到的 ID 必须都能在表里的 rules/pending/groups 中找到。
"""
from __future__ import annotations

import importlib.util
import re
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
TABLE = ROOT / "rules" / "sch-rules.yaml"
DOC = ROOT / "docs" / "sch-rules.md"
FRAME_SCRIPT = ROOT / "scripts" / "audit" / "sch-frame-check.py"
PAGE_SCRIPT = ROOT / "scripts" / "audit" / "schematic-page-rules-audit.py"
SOURCE_SCRIPT = ROOT / "scripts" / "audit" / "sch-source-audit.py"

REQUIRED_TOP = {"version", "kind", "updated", "source", "groups", "severities", "waiver_levels", "rules"}
REQUIRED_RULE = {"title", "group", "severity", "waiver", "enforced_by"}
# 正文里会提到源记录类型与样式取值，它们不是规则 ID
SOURCE_TOKENS = {"RECT", "LINE", "WIRE", "ATTR", "COMPONENT", "CANVAS", "DOCHEAD",
                 "SHORT_DASH", "SOLID", "DASH", "NONE",
                 "CON", "USB", "JP", "XT", "DC", "CN"}


def load_table():
    return yaml.safe_load(TABLE.read_text(encoding="utf-8"))


def load_frame_module():
    spec = importlib.util.spec_from_file_location("sch_frame_check_tbl", FRAME_SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def page_script_rule_ids():
    """schematic-page-rules-audit.py 里所有 au.add(<page>, "ID") 的 ID（含新式带连字符的 SCH-*-nn）。"""
    src = PAGE_SCRIPT.read_text(encoding="utf-8")
    return set(re.findall(r'au\.add\(\s*[^,]+,\s*"([A-Z0-9][A-Z0-9_-]*)"', src))


def source_script_rule_ids():
    """sch-source-audit.py 里所有 add("ID", ...) 的 ID。"""
    src = SOURCE_SCRIPT.read_text(encoding="utf-8")
    return set(re.findall(r'add\(\s*"([A-Z0-9][A-Z0-9_-]*)"', src))


def page_script_native_policy():
    """脚本里的 NATIVE_DRC_POLICY 常量。"""
    spec = importlib.util.spec_from_file_location("sch_page_rules_audit_tbl", PAGE_SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return dict(mod.NATIVE_DRC_POLICY)


def page_script_warn_ids():
    """脚本里 WARN_RULES 集合（决定 warn/error 的真实分派）。"""
    src = PAGE_SCRIPT.read_text(encoding="utf-8")
    m = re.search(r"WARN_RULES\s*=\s*\{(.*?)\}", src, re.S)
    if not m:
        raise AssertionError("schematic-page-rules-audit.py 里找不到 WARN_RULES")
    return set(re.findall(r'"([A-Z0-9_]+)"', m.group(1)))


class TableStructureTest(unittest.TestCase):
    def setUp(self):
        self.t = load_table()

    def test_required_top_level_keys(self):
        missing = REQUIRED_TOP - set(self.t)
        self.assertEqual(missing, set(), f"缺少顶层字段: {missing}")
        self.assertIsInstance(self.t["version"], int)
        self.assertRegex(str(self.t["updated"]), r"^\d{4}-\d{2}-\d{2}$")
        self.assertEqual(self.t["kind"], "lceda-sch-rules")

    def test_every_rule_has_required_fields(self):
        for rid, rule in self.t["rules"].items():
            missing = REQUIRED_RULE - set(rule)
            self.assertEqual(missing, set(), f"{rid} 缺少字段: {missing}")

    def test_severity_and_waiver_are_legal(self):
        for rid, rule in self.t["rules"].items():
            self.assertIn(rule["severity"], self.t["severities"], f"{rid} severity 非法")
            self.assertIn(rule["waiver"], self.t["waiver_levels"], f"{rid} waiver 非法")
            self.assertIn(rule["group"], self.t["groups"], f"{rid} group 未登记")

    def test_enforced_by_files_exist(self):
        for rid, rule in self.t["rules"].items():
            p = ROOT / rule["enforced_by"]
            self.assertTrue(p.exists(), f"{rid} 的 enforced_by 不存在: {rule['enforced_by']}")

    def test_new_style_ids_follow_namespace(self):
        # 新式 ID = SCH-<组>-<两位>，组名允许两段（如 WR-STYLE）；旧式 ID 保留不改名
        for rid in self.t["rules"]:
            if rid.startswith("SCH-"):
                self.assertRegex(rid, r"^SCH-[A-Z]{2,5}(-[A-Z]{2,5})?-\d{2}$", rid)

    def test_rule_count(self):
        self.assertEqual(len(self.t["rules"]), 34, f"规则数变化(={len(self.t['rules'])})，需同轮更新断言与本测试")


class TableMatchesScriptsTest(unittest.TestCase):
    def setUp(self):
        self.t = load_table()
        self.frame_ids = set(load_frame_module().RULES)
        self.page_ids = page_script_rule_ids()
        self.source_ids = source_script_rule_ids()
        # 按 enforced_by 分派，而不是按 ID 前缀猜
        self.table_frame = {r for r, v in self.t["rules"].items() if v["enforced_by"].endswith("sch-frame-check.py")}
        self.table_source = {r for r, v in self.t["rules"].items() if v["enforced_by"].endswith("sch-source-audit.py")}
        self.table_page = {r for r, v in self.t["rules"].items()
                           if r not in self.table_frame and r not in self.table_source}

    def test_sch_sh_ids_match_frame_script(self):
        self.assertEqual(self.table_frame, self.frame_ids,
                         f"仅表有={self.table_frame - self.frame_ids} 仅脚本有={self.frame_ids - self.table_frame}")

    def test_page_ids_match_page_script(self):
        self.assertEqual(self.table_page, self.page_ids,
                         f"仅表有={self.table_page - self.page_ids} 仅脚本有={self.page_ids - self.table_page}")

    def test_source_ids_match_source_script(self):
        self.assertEqual(self.table_source, self.source_ids,
                         f"仅表有={self.table_source - self.source_ids} 仅脚本有={self.source_ids - self.table_source}")

    def test_severity_matches_script_warn_dispatch(self):
        warn = page_script_warn_ids()
        table_warn = {r for r, v in self.t["rules"].items() if r in self.table_page and v["severity"] == "warn"}
        self.assertEqual(table_warn, warn,
                         f"表说 warn 但脚本当 error={table_warn - warn}；脚本 warn 但表未标={warn - table_warn}")

    def test_frame_script_default_severity_matches_table(self):
        mod = load_frame_module()
        for rid, rule in mod.RULES.items():
            self.assertEqual(rule["severity"], self.t["rules"][rid]["severity"], rid)
            self.assertEqual(rule["waiver"], self.t["rules"][rid]["waiver"], rid)

    def test_native_drc_policy_matches_script(self):
        self.assertEqual(self.t["native_drc_policy"], page_script_native_policy(),
                         "rules/sch-rules.yaml 的 native_drc_policy 与脚本常量不一致")

    def test_native_drc_policy_values_legal(self):
        for k, v in self.t["native_drc_policy"].items():
            self.assertIn(v, ("zero", "waived"), f"{k} 策略非法: {v}")


class DocConsistencyTest(unittest.TestCase):
    def setUp(self):
        self.t = load_table()
        # 正文里可以提到 EDA 原生 DRC 规则名（它们是 EDA 的，不是本表的），
        # 允许集合从 native_drc_policy 取，避免测试里再列一份。
        native = set(self.t.get("native_drc_policy") or {})
        self.allowed = (set(self.t["rules"])
                        | {p["id"] for p in (self.t.get("pending") or [])}
                        | set(self.t["groups"])
                        | set(self.t["severities"])
                        | set(self.t["waiver_levels"])
                        | native
                        | SOURCE_TOKENS)
        self.doc = DOC.read_text(encoding="utf-8")

    def test_doc_exists_and_is_not_empty(self):
        self.assertGreater(len(self.doc), 2000, "docs/sch-rules.md 过短，疑似未写正文")

    def test_doc_mentions_every_rule(self):
        missing = [r for r in self.t["rules"] if r not in self.doc]
        self.assertEqual(missing, [], f"正文未覆盖这些规则: {missing}")

    def test_doc_has_no_unknown_ids(self):
        # 只取长度 >=3 的反引号 token，避免 `C` / `U*` 这类单字符被当成规则 ID
        tokens = set(re.findall(r"`([A-Z][A-Z0-9_]{2,}(?:-\d{2})?)`", self.doc))
        unknown = {t for t in tokens if t not in self.allowed}
        self.assertEqual(unknown, set(), f"正文里出现表中不存在的 ID: {sorted(unknown)}")

    def test_pending_rules_are_documented_as_unverifiable(self):
        self.assertTrue("无法机检" in self.doc, "正文缺少「无法机检」章节")
        for rid in ("SCH-BX", "SCH-AT", "SCH-WR-STYLE"):
            self.assertTrue(rid in self.doc, f"{rid} 未在正文的无法机检章节说明")


if __name__ == "__main__":
    unittest.main(verbosity=2)
