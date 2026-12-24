#!/usr/bin/env python3
"""UNO R3 compatibility wrapper for the shared arbitrary-angle planner.

Generic implementation: scripts/fix/pcb-route-chamfer-plan.py
Usage is unchanged: 60-chamfer-plan.py <live-geometry.json> <audit.json> <out-plan.json> [cap_mm]
"""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SHARED = ROOT / "scripts" / "fix" / "pcb-route-chamfer-plan.py"
_spec = importlib.util.spec_from_file_location("pcb_route_chamfer_plan", SHARED)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)

if __name__ == "__main__":
    _mod.main()
