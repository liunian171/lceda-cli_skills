import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/audit/pcb-lifecycle-gate.py"
REPORT_TPL = ROOT / "docs/pcb-design-report-template.md"
ECO_TPL = ROOT / "docs/pcb-eco-template.md"

REPORT_SECTIONS = [
    ("1. 概要、版本与交付范围", "本版报告对应 requirements v1 与 policy v1，交付范围为布局到 release gate 候选，不含 Gerber 和制造包。"),
    ("2. 板框、机械、接口与装配", "板框为 58x42mm 四层板，四个安装孔等边距，USB、排针和测试点位置均有用户确认和快照证据。"),
    ("3. 层叠、工艺与阻抗边界", "四层 FR4 默认叠层已回读；受控阻抗和板厂工艺未做签核，明确列为 OPEN，不当作已通过。"),
    ("4. 电源、保护、热与载流", "电源入口、3.3V 轨与保护器件路径已记录；载流与热仅估算，未做样机实测，保持 OPEN/EST。"),
    ("5. 关键信号、布线与铺铜策略", "USB/时钟/复位关键网优先并锁定；四层实填铺铜已回读，DRC 与 policy/geometry 审计证据在 evidence 目录。"),
    ("6. 布局、丝印、位号与可装配性", "布局优先级、对齐组、GND via、位号和用户丝印分类均已按 spec 检查；渲染与 1:1 目检为 OPEN/已有记录。"),
    ("7. 验收证据与结果", "已执行原生 DRC、geometry、routing policy、layout quality、footprint silk 和统一 release gate，证据见 front matter。"),
    ("8. 变更、未验证项与制造放行边界", "本版无未关闭 PCB ECO；热、EMC、阻抗、载流、DFM、Gerber/坐标/3D 未签核，G6 下单需用户另行批准。"),
    ("9. 交付结论与遗留事项", "PCB 达到当前 release gate 候选；制造包与板厂 DFM 未完成，后续按 OPEN 项关闭并重新跑门禁。"),
]
ECO_SECTIONS = [
    ("1. 变更原因与用户原文", "用户于 2026-12-25 明确要求将 SW1 略移开 J6 给 ICSP 丝印留空间，来源为对话原文。"),
    ("2. 变更前后差异", "修改前 SW1 在旧坐标，修改后移动到新坐标并重接 RESET/GND 两条受影响路径；旧/新文件均有快照。"),
    ("3. 影响分析", "受影响器件 SW1、RESET/GND 走线、相关过孔、铺铜与丝印；关键 USB/时钟网络不受影响。"),
    ("4. 回流/授权与版本", "属于用户已点名局部布局整改，不需要重走 Kickoff 或原理图 ECO；requirements/policy/placement 版本不变。"),
    ("5. 执行与回滚步骤", "写前备份实际工程到备份目录；只做 SW1 局部移动和受影响网络重布；失败则从备份回滚并重读 DRC。"),
    ("6. 验证计划与判据", "写后重建铺铜并回读；原生 DRC passed、geometry 0、policy PASS、release gate releaseReady 为 true。"),
    ("7. 原理图/上游联动", "本次仅局部布局与布线改动，不改物料、位号、引脚映射和网表，无需原理图变更；已核对网表成员不变。"),
    ("8. 未验证项与关闭条件", "热/EMC/阻抗仍保持 OPEN；SW1 移动后 DRC、几何、铺铜和 release gate 全部通过后可关闭本 ECO。"),
    ("9. 验证证据与关闭记录", "关闭时在此列实际 evidence 文件、DRC 计数、release gate 字段和回滚结论；剩余 OPEN 保持记录。"),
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


def write_ev(root, names):
    (root / "evidence").mkdir(exist_ok=True)
    out = {}
    for n in names:
        p = root / "evidence" / n
        p.write_text("{}\n", encoding="utf-8")
        out[n] = "evidence/" + n
    return out


def front_matter(fm):
    lines = ["---"]
    for k, v in fm.items():
        if isinstance(v, list):
            lines.append(f"{k}:")
            lines += [f"  - {x}" for x in v]
        elif isinstance(v, bool):
            lines.append(f"{k}: {'true' if v else 'false'}")
        elif isinstance(v, int):
            lines.append(f"{k}: {v}")
        else:
            lines.append(f"{k}: {json.dumps(v, ensure_ascii=False)}")
    lines += ["---", ""]
    return lines


def report_text(ev, status="complete", types=None, evidence_keys=None, **overrides):
    types = types if types is not None else ["pcb-drc", "geometry", "routing-policy", "layout-quality", "release-gate", "render"]
    keys = evidence_keys if evidence_keys is not None else list(ev.keys())
    fm = {
        "schema": "lceda-pcb-design-report/v1", "stage": "pcb", "project": "demo", "version": 1,
        "date": "2026-12-25", "status": status, "requirements_summary": "requirements.md",
        "requirements_version": 1, "routing_policy": "policy.yaml", "placement_plan": "placement.json",
        "layout_spec": "layout.yaml", "prepared_by": "executor", "verified_by": "independent reviewer",
        "source": "user request 2026-12-25", "evidence_types": types, "evidence": [ev[k] for k in keys],
    }
    fm.update(overrides)
    lines = front_matter(fm) + ["# PCB 设计报告 — demo", ""]
    for title, body in REPORT_SECTIONS:
        lines += [f"## {title}", body, ""]
    return "\n".join(lines)


def eco_text(ev, status="approved", cls="layout", affects=None, types=None, result="", evidence_keys=None,
             requires_kickoff=False, requires_schematic_change=False, schematic_eco="", **overrides):
    affects = affects if affects is not None else ["pcb", "placement", "routing", "silk"]
    types = types if types is not None else []
    keys = evidence_keys if evidence_keys is not None else []
    fm = {
        "schema": "lceda-pcb-eco/v1", "id": "PCB-ECO-001", "project": "demo", "date": "2026-12-25",
        "status": status, "change_class": cls, "requested_by": "user", "confirmed_by": "user (2026-12-25)",
        "source": "user request 2026-12-25", "requirements_before": 1, "requirements_after": 1,
        "affects": affects, "requires_kickoff": requires_kickoff,
        "requires_schematic_change": requires_schematic_change, "schematic_eco": schematic_eco,
        "evidence_types": types, "evidence": [ev[k] for k in keys], "verification_result": result,
    }
    fm.update(overrides)
    lines = front_matter(fm) + ["# PCB ECO — demo", ""]
    for title, body in ECO_SECTIONS:
        lines += [f"## {title}", body, ""]
    return "\n".join(lines)


class PcbLifecycleGateTest(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.root = Path(self.td.name)
        for name, content in {
            "requirements.md": "confirmed requirements\n", "policy.yaml": "schema: demo\n",
            "placement.json": "{}\n", "layout.yaml": "schema: demo\n",
            "eco/ECO-001.md": "---\nschema: lceda-schematic-eco/v1\nid: ECO-001\nstatus: verified\n---\n",
        }.items():
            p = self.root / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(content, encoding="utf-8")
        ev_names = ["pcb-drc.json", "geometry.json", "routing-policy.json", "layout-quality.json",
                    "release-gate.json", "render.png", "netmap.json", "drc.json"]
        self.ev = write_ev(self.root, ev_names)

    def tearDown(self):
        self.td.cleanup()

    def write(self, name, text):
        p = self.root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        return p

    def test_report_template_draft_is_blocked(self):
        rc, v = run("report", REPORT_TPL, ROOT)
        self.assertEqual(rc, 1)
        self.assertFalse(v["ok"])
        codes = {e["code"] for e in v["errors"]}
        self.assertIn("REPORT_NOT_COMPLETE", codes)
        self.assertIn("EVIDENCE_TYPES_MISSING", codes)

    def test_complete_report_passes_with_all_dependencies_and_evidence(self):
        p = self.write("report.md", report_text(self.ev))
        out = self.root / "report-gate.json"
        rc, v = run("report", p, self.root, out=out)
        self.assertEqual(rc, 0, v["errors"])
        self.assertTrue(v["ok"])
        self.assertEqual(v["checkedSections"], [t.split(". ", 1)[1] for t, _ in REPORT_SECTIONS])
        self.assertIn("release-gate", v["evidenceTypes"])

    def test_report_missing_evidence_file_or_type_fails(self):
        p = self.write("report.md", report_text(self.ev, evidence_keys=[]))
        rc, v = run("report", p, self.root)
        self.assertEqual(rc, 1)
        self.assertIn("EVIDENCE_MISSING", {e["code"] for e in v["errors"]})
        p2 = self.write("report2.md", report_text(self.ev, types=["pcb-drc", "geometry"]))
        rc, v = run("report", p2, self.root)
        self.assertEqual(rc, 1)
        self.assertIn("EVIDENCE_TYPES_INCOMPLETE", {e["code"] for e in v["errors"]})

    def test_report_missing_dependency_or_section_fails(self):
        p = self.write("report-bad-dep.md", report_text(self.ev, routing_policy="missing.yaml"))
        rc, v = run("report", p, self.root)
        self.assertEqual(rc, 1)
        self.assertIn("ROUTING_POLICY_FILE_MISSING", {e["code"] for e in v["errors"]})
        txt = report_text(self.ev).replace("## 5. 关键信号、布线与铺铜策略", "## 5. 其他")
        p2 = self.write("report-bad-sec.md", txt)
        rc, v = run("report", p2, self.root)
        self.assertEqual(rc, 1)
        self.assertIn("REQUIRED_SECTION_MISSING", {e["code"] for e in v["errors"]})

    def test_eco_template_draft_is_blocked(self):
        rc, v = run("eco", ECO_TPL, ROOT, mode="plan")
        self.assertEqual(rc, 1)
        codes = {e["code"] for e in v["errors"]}
        self.assertIn("ECO_NOT_APPROVED", codes)
        self.assertIn("CONFIRMED_BY_MISSING", codes)

    def test_eco_plan_passes_for_approved_local_change(self):
        p = self.write("pcb-eco/PCB-ECO-001.md", eco_text(self.ev))
        rc, v = run("eco", p, self.root, mode="plan")
        self.assertEqual(rc, 0, v["errors"])
        self.assertTrue(v["ok"])
        self.assertEqual(v["change_class"], "layout")

    def test_eco_missing_pcb_affect_is_blocked(self):
        p = self.write("pcb-eco/PCB-ECO-bad.md", eco_text(self.ev, affects=["routing", "silk"]))
        rc, v = run("eco", p, self.root, mode="plan")
        self.assertEqual(rc, 1)
        self.assertIn("PCB_AFFECT_MISSING", {e["code"] for e in v["errors"]})

    def test_mechanical_or_stackup_requires_kickoff_recheck(self):
        p = self.write("pcb-eco/PCB-ECO-mech.md", eco_text(self.ev, cls="mechanical", requires_kickoff=False))
        rc, v = run("eco", p, self.root, mode="plan")
        self.assertEqual(rc, 1)
        self.assertIn("KICKOFF_RECHECK_REQUIRED", {e["code"] for e in v["errors"]})
        p2 = self.write("pcb-eco/PCB-ECO-mech2.md", eco_text(self.ev, cls="mechanical", requires_kickoff=True))
        rc, v = run("eco", p2, self.root, mode="plan")
        self.assertEqual(rc, 0, v["errors"])

    def test_schematic_change_requires_existing_schematic_eco_and_close_status(self):
        p = self.write("pcb-eco/PCB-ECO-sch-bad.md", eco_text(self.ev, requires_schematic_change=True, schematic_eco=""))
        rc, v = run("eco", p, self.root, mode="plan")
        self.assertEqual(rc, 1)
        self.assertIn("SCHEMATIC_ECO_REF_MISSING", {e["code"] for e in v["errors"]})
        p2 = self.write("pcb-eco/PCB-ECO-sch.md", eco_text(self.ev, requires_schematic_change=True, schematic_eco="eco/ECO-001.md"))
        rc, v = run("eco", p2, self.root, mode="plan")
        self.assertEqual(rc, 0, v["errors"])

    def test_eco_close_requires_verified_pass_and_evidence(self):
        keys = list(self.ev.keys())
        types = ["pcb-drc", "geometry", "routing-policy", "layout-quality", "release-gate", "render", "netmap", "drc"]
        p = self.write("pcb-eco/PCB-ECO-good.md", eco_text(
            self.ev, status="verified", cls="layout", affects=["pcb", "placement", "routing", "silk"],
            types=types, result="pass", evidence_keys=keys, requires_schematic_change=True, schematic_eco="eco/ECO-001.md"))
        rc, v = run("eco", p, self.root, mode="close")
        self.assertEqual(rc, 0, v["errors"])
        p2 = self.write("pcb-eco/PCB-ECO-no.md", eco_text(
            self.ev, status="approved", types=types, result="pass", evidence_keys=keys))
        rc, v = run("eco", p2, self.root, mode="close")
        self.assertEqual(rc, 1)
        self.assertIn("ECO_NOT_VERIFIED", {e["code"] for e in v["errors"]})
        p3 = self.write("pcb-eco/PCB-ECO-noev.md", eco_text(
            self.ev, status="verified", types=["pcb-drc"], result="pass", evidence_keys=keys))
        rc, v = run("eco", p3, self.root, mode="close")
        self.assertEqual(rc, 1)
        self.assertIn("EVIDENCE_TYPES_INCOMPLETE", {e["code"] for e in v["errors"]})

    def test_skill_wires_pcb_workflow_report_and_eco(self):
        s = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        for text in ("pcb-workflow.md", "pcb-design-report-template.md", "pcb-eco-template.md",
                     "pcb-lifecycle-gate.py", "--kind report", "--kind eco", "PCB 绘制过程中的合规保障"):
            self.assertIn(text, s, text)


if __name__ == "__main__":
    unittest.main()
