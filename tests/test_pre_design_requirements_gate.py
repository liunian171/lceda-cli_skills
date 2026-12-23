import json, re, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/audit/pre-design-requirements-gate.py"
TPL_SCH = ROOT / "docs/schematic-requirements-summary-template.md"
TPL_PCB = ROOT / "docs/pcb-requirements-summary-template.md"


def run(stage, path, out=None):
    args = [sys.executable, str(SCRIPT), "--stage", stage, "--file", str(path)]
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


def confirmed(text, stage):
    text = text.replace("stage: schematic", f"stage: {stage}").replace("stage: pcb", f"stage: {stage}")
    text = text.replace("project: <项目名>", "project: demo-board")
    text = text.replace("status: draft", "status: confirmed")
    text = text.replace('confirmed_by: ""', "confirmed_by: user")
    text = re.sub(r'^source: .*$', 'source: "user request 2026-12-24"', text, flags=re.M)
    return text


class PreDesignRequirementsGateTest(unittest.TestCase):
    def test_draft_template_is_blocked(self):
        rc, v = run("schematic", TPL_SCH)
        self.assertEqual(rc, 1)
        self.assertFalse(v["ok"])
        codes = {e["code"] for e in v["errors"]}
        self.assertIn("NOT_USER_CONFIRMED", codes)
        self.assertIn("PROJECT_MISSING", codes)

    def test_confirmed_schematic_summary_passes_with_all_sections(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "schematic-requirements-summary.md"
            p.write_text(confirmed(TPL_SCH.read_text(encoding="utf-8"), "schematic"), encoding="utf-8")
            out = Path(td) / "gate.json"
            rc, v = run("schematic", p, out)
            self.assertEqual(rc, 0, v["errors"])
            self.assertTrue(v["ok"])
            self.assertEqual(len(v["checkedSections"]), 8)
            self.assertIn("功能与使用场景", v["checkedSections"])
            self.assertEqual(v["confirmed_by"], "user")

    def test_confirmed_pcb_summary_passes_with_all_sections(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "pcb-requirements-summary.md"
            p.write_text(confirmed(TPL_PCB.read_text(encoding="utf-8"), "pcb"), encoding="utf-8")
            rc, v = run("pcb", p)
            self.assertEqual(rc, 0, v["errors"])
            self.assertTrue(v["ok"])
            self.assertEqual(len(v["checkedSections"]), 9)
            self.assertIn("机械、板框、安装孔与接口位置", v["checkedSections"])
            self.assertIn("布局对齐、GND via、丝印与位号要求", v["checkedSections"])

    def test_wrong_stage_and_missing_section_fail(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "x.md"
            p.write_text(confirmed(TPL_PCB.read_text(encoding="utf-8"), "pcb"), encoding="utf-8")
            rc, v = run("schematic", p)
            self.assertEqual(rc, 1)
            self.assertIn("STAGE_MISMATCH", {e["code"] for e in v["errors"]})
            txt = p.read_text(encoding="utf-8").replace("## 5. 电源、保护、热与载流边界", "## 5. 其他")
            p.write_text(txt, encoding="utf-8")
            rc, v = run("pcb", p)
            self.assertEqual(rc, 1)
            self.assertIn("REQUIRED_SECTION_MISSING", {e["code"] for e in v["errors"]})

    def test_skill_requires_both_pre_drawing_gates(self):
        s = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("开工前要求基线门禁", s)
        self.assertIn("schematic-requirements-summary.md", s)
        self.assertIn("pcb-requirements-summary.md", s)
        self.assertIn("pre-design-requirements-gate.py", s)
        for phrase in ("任何原理图写操作之前", "任何 PCB 写操作之前", "必须实际向用户发问", "confirmed"):
            self.assertIn(phrase, s)


if __name__ == "__main__":
    unittest.main()
