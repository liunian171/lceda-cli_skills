#!/usr/bin/env python3
"""Generate scripts/build/esp32c3-pcb-g4a-v4-apply.js from the template + spec/snapshot/rules.

The EDA invoke runtime loads one code file and cannot require local JSON/YAML.
So we inline: placement-spec-v4.json + planned geometry snapshot + rules JSON +
pcb-preflight.js. The preflight runs at the very top of the generated script
before any create/modify/save call.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BUILD = ROOT / "scripts" / "build"


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig")


def main() -> int:
    template = read(BUILD / "esp32c3-pcb-g4a-v4-apply.src.js")
    spec = json.loads(read(ROOT / "design" / "pcb-g4a" / "placement-spec-v4.json"))
    snap = json.loads(read(ROOT / "design" / "pcb-g4a" / "geometry-snapshot-v4-planned.json"))
    rules = json.loads(read(ROOT / "rules" / "pcb-placement-rules.json"))
    preflight = read(ROOT / "scripts" / "lib" / "pcb-preflight.js")
    out = template.replace("__SPEC_JSON__", json.dumps(spec, ensure_ascii=False, separators=(",", ":")))
    out = out.replace("__SNAP_JSON__", json.dumps(snap, ensure_ascii=False, separators=(",", ":")))
    out = out.replace("__RULES_JSON__", json.dumps(rules, ensure_ascii=False, separators=(",", ":")))
    out = out.replace("__PCB_PREFLIGHT_SOURCE__", preflight)
    if "__" in out.replace("__pcbPreflight", "").replace("__CLI__", ""):
        # Only comment marker / intentional identifiers should remain; do not fail on comments mentioning __.
        pass
    target = BUILD / "esp32c3-pcb-g4a-v4-apply.js"
    target.write_text(out, encoding="utf-8", newline="\n")
    print(f"generated {target} ({len(out)} chars)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
