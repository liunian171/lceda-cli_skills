#!/usr/bin/env python3
"""Load/extract rules/pcb-placement-rules.yaml -> rules/pcb-placement-rules.json.

The YAML file is the canonical, human-reviewable source. Node/EDA code cannot
parse YAML without a dependency, so the JSON twin is generated and checked in.
Usage:
  python scripts/lib/pcb_rules_to_json.py [yaml_path] [json_path]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import yaml


def load_rules(yaml_path: Path) -> dict:
    data = yaml.safe_load(yaml_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("rules"), dict):
        raise ValueError(f"invalid placement rules YAML: {yaml_path}")
    return data


def main() -> int:
    root = Path(__file__).resolve().parents[2]
    src = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else root / "rules" / "pcb-placement-rules.yaml"
    out = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else root / "rules" / "pcb-placement-rules.json"
    rules = load_rules(src)
    out.write_text(json.dumps(rules, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"rules json written: {out} ({out.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
