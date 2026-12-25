import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/audit/schematic-lifecycle-gate.py"
REPORT_TPL = ROOT / "docs/schematic-design-report-template.md"
ECO_TPL = ROOT / "docs/schematic-eco-template.md"

REPORT_SECTIONS = [
    ("1. 概要、版本与交付范围", "本版报告对应 requirements v1，交付范围为原理图与网表，不包含 PCB 制造包。"),
    ("2. 功能架构与设计意图", "系统包含 USB 输入、保护、LDO 与主控；接口和电源树按需求文档设计。"),
    ("3. 电源、保护与热边界", "输入为 5V，3.3V 轨由 LDO 提供；热与载流仍为 OPEN，未做实测。"),
    ("4. 接口、引脚分配与关键网络", "连接器、测试点、NC 脚和关键 USB/时钟/复位网络均已记录在网表与引脚表。"),
    ("5. 选型与 BOM", "关键料号与 LCSC 编号来源于 selection.json，BOM ref/数量与 selection 一致。"),
    ("6. 验收证据与结果", "已执行 netMap 逐键 diff、原生 DRC、wire/graph/coincide 审计与 renderRegion 目检，全部证据见文件。"),
    ("7. 变更、未验证项与上电注意", "本版无未关闭 ECO；热、EMC、载流未验证，上电前须限流并遵守使用说明。"),
    ("8. 交付结论与遗留事项", "原理图完成，可交 PCB 作为冻结输入；未验证项保持 OPEN，不得当作制造签核。"),
]
ECO_SECTIONS = [
    ("1. 变更原因与用户原文", "用户于 2026-12-25 明确要求更换 LDO 型号并保持原功能，来源为对话原文。"),
    ("2. 变更前后差异", "修改前 U2 为旧型号，修改后为新型号；LCSC、MPN、值与引脚映射按证据更新。"),
    ("3. 影响分析", "受影响 selection、BOM、符号封装、原理图簇网表；USB/时钟网络不受影响。"),
    ("4. 回流路径与版本", "从 requirements v1 的 selection 阶段回流，requirements 更新到 v2，旧版证据保留。"),
    ("5. 执行与回滚步骤", "写入前备份实际工程与 selection 到备份目录；按单簇重新生成；失败则回滚备份。"),
    ("6. 验证计划与判据", "写后逐键 diff netMap，原生 DRC 为 0，wire/graph/coincide 与渲染目检无新增问题。"),
    ("7. PCB 影响与处理", "PCB 已开始，必须更新封装焊盘引脚与受影响走线，重布受影响网络并重建铺铜，重跑 PCB 全套门禁。"),
    ("8. 未验证项与关闭条件", "热与 EMC 仍未实测；完成原理图和 PCB 证据并确认无回归后可关闭本 ECO。"),
    ("9. 验证证据与关闭记录", "关闭时在此列出真实 evidence 文件、关键返回数值与剩余 OPEN 项。"),
]


def run(kind, path, root, mode=None, out=None):
    args = [sys.executable, str(SCRIPT), "--kind", kind, "--file", str(path), "--root", str(root)]
    if mode:
        args += ["--mode", mode]
    if out:
        args += ["--out", str(out)]
    p = subprocess.run(args, capture_output=True, text=True, encoding="utf-8")
    try:
        payload = json.loads(p.stdout)
    except Exception:
        raise AssertionError(f"gate output not JSON: {p.stdout!r} stderr={p.stderr!r}")
    if out and Path(out).exists():
        payload = json.loads(Path(out).read_text(encoding="utf-8"))
    return p.returncode, payload


def make_evidence(root):
    (root / "evidence").mkdir(exist_ok=True)
    files = {}
    for name in ("netmap.json", "drc.json", "render.txt", "pcb-drc.json", "pcb-gate.json"):
        p = root / "evidence" / name
        p.write_text("{}\n", encoding="utf-8")
        files[name] = ("evidence/" + name)
    # 规则审计证据：门禁要求 ok=true 且 error 级违规为 0（只存在是不够的）
    rules = root / "evidence" / "rules.json"
    rules.write_text(json.dumps({
        "schema": "schematic-page-rules-audit/v1", "ok": True,
        "counts": {"error": 0, "warn": 0, "total": 0}, "byRule": {}, "findings": [],
    }, ensure_ascii=False), encoding="utf-8")
    files["rules.json"] = "evidence/rules.json"
    return files


def report_text(ev, status="complete", types=None, requirements="requirements.md", **overrides):
    types = types if types is not None else ["netmap", "drc", "render", "rules"]
    fm = {
        "schema": "lceda-schematic-design-report/v1", "stage": "schematic", "project": "demo", "version": 1,
        "date": "2026-12-25", "status": status, "requirements_summary": requirements,
        "requirements_version": 1, "prepared_by": "executor", "verified_by": "independent reviewer",
        "source": "user request 2026-12-25", "evidence_types": types,
        "evidence": [ev[k] for k in ("netmap.json", "drc.json", "render.txt", "rules.json")],
    }
    for k, v in overrides.items():
        fm[k] = v
    lines = ["---"]
    for k, v in fm.items():
        if isinstance(v, list):
            lines += [f"{k}:"] + [f"  - {x}" for x in v]
        else:
            lines.append(f"{k}: {json.dumps(v, ensure_ascii=False) if isinstance(v, str) else v}")
    lines += ["---", "", "# 原理图设计报告 — demo", ""]
    for title, body in REPORT_SECTIONS:
        lines += [f"## {title}", body, ""]
    return "\n".join(lines)


def eco_text(evidence, status="approved", change_class="part", affects=None, pcb_started=True,
             types=None, result="", evidence_keys=None, **overrides):
    affects = affects if affects is not None else ["requirements", "selection", "schematic", "pcb"]
    types = types if types is not None else []
    keys = evidence_keys if evidence_keys is not None else []
    fm = {
        "schema": "lceda-schematic-eco/v1", "id": "ECO-001", "project": "demo", "date": "2026-12-25",
        "status": status, "change_class": change_class, "requested_by": "user", "confirmed_by": "user (2026-12-25)",
        "source": "user request 2026-12-25", "pcb_started": pcb_started, "requirements_before": 1,
        "requirements_after": 2, "affects": affects, "evidence_types": types,
        "evidence": [evidence[k] for k in keys], "verification_result": result,
    }
    for k, v in overrides.items():
        fm[k] = v
    lines = ["---"]
    for k, v in fm.items():
        if isinstance(v, list):
            lines += [f"{k}:"] + [f"  - {x}" for x in v]
        else:
            if isinstance(v, bool):
                sv = "true" if v else "false"
            elif isinstance(v, int):
                sv = str(v)
            else:
                sv = json.dumps(v, ensure_ascii=False)
            lines.append(f"{k}: {sv}")
    lines += ["---", "", "# ECO — demo", ""]
    for title, body in ECO_SECTIONS:
        lines += [f"## {title}", body, ""]
    return "\n".join(lines)


class SchematicLifecycleGateTest(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.root = Path(self.td.name)
        (self.root / "requirements.md").write_text("confirmed requirements\n", encoding="utf-8")
        self.evidence = make_evidence(self.root)

    def tearDown(self):
        self.td.cleanup()

    def write(self, name, text):
        p = self.root / name
        p.write_text(text, encoding="utf-8")
        return p

    def test_report_template_draft_is_blocked(self):
        rc, v = run("report", REPORT_TPL, ROOT)
        self.assertEqual(rc, 1)
        self.assertFalse(v["ok"])
        codes = {e["code"] for e in v["errors"]}
        self.assertIn("REPORT_NOT_COMPLETE", codes)
        self.assertIn("EVIDENCE_TYPES_MISSING", codes)

    def test_complete_report_passes_with_existing_evidence(self):
        p = self.write("report.md", report_text(self.evidence))
        out = self.root / "report-gate.json"
        rc, v = run("report", p, self.root, out=out)
        self.assertEqual(rc, 0, v["errors"])
        self.assertTrue(v["ok"])
        self.assertEqual(v["checkedSections"], [t.split(". ", 1)[1] for t, _ in REPORT_SECTIONS])
        self.assertIn("netmap", v["evidenceTypes"])

    def test_report_missing_evidence_file_or_type_fails(self):
        p = self.write("report.md", report_text(self.evidence, evidence=["missing.json"]))
        rc, v = run("report", p, self.root)
        self.assertEqual(rc, 1)
        self.assertIn("EVIDENCE_FILE_MISSING", {e["code"] for e in v["errors"]})
        p2 = self.write("report2.md", report_text(self.evidence, types=["netmap", "drc"]))
        rc, v = run("report", p2, self.root)
        self.assertEqual(rc, 1)
        self.assertIn("EVIDENCE_TYPES_INCOMPLETE", {e["code"] for e in v["errors"]})

    def test_report_missing_section_fails(self):
        txt = report_text(self.evidence).replace("## 3. 电源、保护与热边界", "## 3. 其他")
        p = self.write("report-bad.md", txt)
        rc, v = run("report", p, self.root)
        self.assertEqual(rc, 1)
        self.assertIn("REQUIRED_SECTION_MISSING", {e["code"] for e in v["errors"]})

    # ---- 规则审计证据必须真清零（2026-12-26 加严） ----
    def _rules(self, doc):
        (self.root / "evidence" / "rules.json").write_text(
            json.dumps(doc, ensure_ascii=False), encoding="utf-8")

    def test_rules_evidence_missing_blocks(self):
        (self.root / "evidence" / "rules.json").unlink()
        p = self.write("report-norules.md", report_text(self.evidence))
        rc, v = run("report", p, self.root)
        self.assertEqual(rc, 1)
        self.assertIn("RULES_EVIDENCE_MISSING", {e["code"] for e in v["errors"]})

    def test_rules_evidence_with_error_violations_blocks(self):
        self._rules({"schema": "schematic-page-rules-audit/v1", "ok": False,
                     "counts": {"error": 2, "warn": 0, "total": 2},
                     "byRule": {"SEG_DIAG": 2},
                     "findings": [{"page": "P1", "rule": "SEG_DIAG", "severity": "error", "detail": "x"},
                                  {"page": "P1", "rule": "SEG_DIAG", "severity": "error", "detail": "y"}]})
        p = self.write("report-err.md", report_text(self.evidence))
        rc, v = run("report", p, self.root)
        self.assertEqual(rc, 1)
        codes = {e["code"] for e in v["errors"]}
        self.assertIn("RULES_EVIDENCE_NOT_OK", codes)
        self.assertIn("RULES_ERRORS_PRESENT", codes)
        self.assertEqual(v["rulesEvidence"]["errorViolations"], 2)

    def test_rules_evidence_ok_true_but_errors_present_blocks(self):
        # 防「ok 字段说 true、findings 里其实有 error」的矛盾证据
        self._rules({"schema": "schematic-page-rules-audit/v1", "ok": True,
                     "counts": {"error": 1},
                     "findings": [{"page": "P1", "rule": "GRID_OFF_5", "severity": "error", "detail": "z"}]})
        p = self.write("report-mixed.md", report_text(self.evidence))
        rc, v = run("report", p, self.root)
        self.assertEqual(rc, 1)
        self.assertIn("RULES_ERRORS_PRESENT", {e["code"] for e in v["errors"]})

    def test_rules_evidence_accepts_frame_check_schema(self):
        self._rules({"schema": "lceda-sch-frame-check/v1", "ok": True,
                     "violations": [{"rule": "SCH-SH-04", "severity": "warn", "count": 3, "page": "P1"}],
                     "pages": [], "unverifiable": []})
        p = self.write("report-frame.md", report_text(self.evidence))
        rc, v = run("report", p, self.root)
        self.assertEqual(rc, 0, v["errors"])
        self.assertEqual(v["rulesEvidence"]["files"], 1)
        self.assertEqual(v["rulesEvidence"]["errorViolations"], 0)

    def test_rules_evidence_accepts_multi_brief_results(self):
        self._rules({"schema": "lceda-sch-frame-check/v1",
                     "results": [{"schema": "lceda-sch-frame-check/v1", "ok": True, "violations": []},
                                 {"schema": "lceda-sch-frame-check/v1", "ok": True, "violations": []}]})
        p = self.write("report-multi.md", report_text(self.evidence))
        rc, v = run("report", p, self.root)
        self.assertEqual(rc, 0, v["errors"])
        self.assertEqual(v["rulesEvidence"]["files"], 1)
        self.assertEqual(v["rulesEvidence"]["errorViolations"], 0)

    def test_eco_template_draft_is_blocked(self):
        rc, v = run("eco", ECO_TPL, ROOT, mode="plan")
        self.assertEqual(rc, 1)
        codes = {e["code"] for e in v["errors"]}
        self.assertIn("ECO_NOT_APPROVED", codes)
        self.assertIn("CONFIRMED_BY_MISSING", codes)

    def test_eco_plan_passes_for_approved_pcb_change(self):
        p = self.write("ECO-001.md", eco_text(self.evidence))
        out = self.root / "eco-plan.json"
        rc, v = run("eco", p, self.root, mode="plan", out=out)
        self.assertEqual(rc, 0, v["errors"])
        self.assertTrue(v["ok"])
        self.assertEqual(v["change_class"], "part")
        self.assertTrue(v["pcb_started"])

    def test_eco_pcb_started_without_pcb_affect_is_blocked(self):
        p = self.write("ECO-bad.md", eco_text(self.evidence, affects=["requirements", "selection", "schematic"]))
        rc, v = run("eco", p, self.root, mode="plan")
        self.assertEqual(rc, 1)
        self.assertIn("PCB_IMPACT_NOT_DECLARED", {e["code"] for e in v["errors"]})

    def test_eco_close_requires_verified_and_pcb_evidence(self):
        keys = ["netmap.json", "drc.json", "pcb-drc.json", "pcb-gate.json"]
        types = ["netmap", "drc", "pcb-drc", "pcb-release-gate"]
        p = self.write("ECO-good.md", eco_text(self.evidence, status="verified", types=types, result="pass", evidence_keys=keys))
        rc, v = run("eco", p, self.root, mode="close")
        self.assertEqual(rc, 0, v["errors"])
        self.assertTrue(v["ok"])
        p2 = self.write("ECO-notverified.md", eco_text(self.evidence, status="approved", types=types, result="pass", evidence_keys=keys))
        rc, v = run("eco", p2, self.root, mode="close")
        self.assertEqual(rc, 1)
        self.assertIn("ECO_NOT_VERIFIED", {e["code"] for e in v["errors"]})
        p3 = self.write("ECO-noev.md", eco_text(self.evidence, status="verified", types=["netmap", "drc"], result="pass", evidence_keys=keys))
        rc, v = run("eco", p3, self.root, mode="close")
        self.assertEqual(rc, 1)
        self.assertIn("EVIDENCE_TYPES_INCOMPLETE", {e["code"] for e in v["errors"]})

    def test_pcb_not_started_does_not_require_pcb_affect(self):
        p = self.write("ECO-sch.md", eco_text(self.evidence, affects=["requirements", "selection", "schematic"], pcb_started=False))
        rc, v = run("eco", p, self.root, mode="plan")
        self.assertEqual(rc, 0, v["errors"])

    def test_skill_wires_the_new_docs_and_gates(self):
        s = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        for text in ("schematic-workflow.md", "schematic-design-report-template.md", "schematic-eco-template.md",
                     "schematic-lifecycle-gate.py", "--kind report", "--kind eco", "--mode close", "pcb_started"):
            self.assertIn(text, s, text)


if __name__ == "__main__":
    unittest.main()
