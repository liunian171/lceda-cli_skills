#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Smoke test for the offline end-to-end orchestrator."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "design" / "run_pipeline.py"
REQ = ROOT / "examples" / "pipeline" / "ldo-led" / "requirements.json"


class RunPipelineTests(unittest.TestCase):
    def test_ldo_led_end_to_end_offline(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "out"
            r = subprocess.run(
                [sys.executable, str(SCRIPT), "--requirements", str(REQ),
                 "--out-dir", str(out), "--no-js", "--quiet"],
                cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace",
            )
            self.assertEqual(r.returncode, 0, r.stdout + "\n" + r.stderr)
            summary = json.loads((out / "pipeline-summary.json").read_text(encoding="utf-8"))
            self.assertEqual(summary["components"], 5)
            self.assertEqual(summary["selectionNets"], 4)
            self.assertEqual(summary["clusters"], 1)
            self.assertEqual(summary["wiredNets"], 4)
            self.assertEqual(summary["wiringUnresolved"], 0)
            self.assertEqual(summary["pages"], 1)
            for name in ("selection.json", "wiring-plan.json", "page-plan.json"):
                self.assertTrue((out / name).exists(), name)
            cluster = json.loads((out / "clusters" / "c1.json").read_text(encoding="utf-8"))
            self.assertEqual(cluster["schema"], "lceda-cluster-spec-v1")
            self.assertEqual(len(cluster["components"]), 5)
            self.assertEqual(len(cluster["wires"]), 4)

    def test_pipeline_is_deterministic(self):
        with tempfile.TemporaryDirectory() as td:
            a, b = Path(td) / "a", Path(td) / "b"
            for out in (a, b):
                r = subprocess.run(
                    [sys.executable, str(SCRIPT), "--requirements", str(REQ),
                     "--out-dir", str(out), "--no-js", "--quiet"],
                    cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace",
                )
                self.assertEqual(r.returncode, 0, r.stderr)
            for name in ("selection.json", "wiring-plan.json", "page-plan.json"):
                self.assertEqual((a / name).read_bytes(), (b / name).read_bytes(), name)


if __name__ == "__main__":
    unittest.main()
