#!/usr/bin/env python3
"""Build a planned geometry snapshot (mm) from placement-spec + imported footprint pads.

Used for offline pre-write preflight and negative tests. The EDA readback snapshot
(design/_tmp/pcb-snapshot-probe.js) remains the final source of truth after write.

Usage:
  python scripts/lib/pcb_plan_snapshot.py <spec.json> <imported-geometry.json> <holes-source-snapshot.json> <out.json>
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path


def rot_xy(x: float, y: float, deg: float) -> tuple[float, float]:
    a = math.radians(deg % 360)
    c, s = math.cos(a), math.sin(a)
    return x * c - y * s, x * s + y * c


def read(path: str) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def build(spec: dict, imported: list[dict], holes: list[dict]) -> dict:
    by_ref = {c["ref"]: c for c in imported}
    components: dict = {}
    for pl in spec["components"]:
        ref = pl["ref"]
        raw = by_ref[ref]
        pads = []
        for p in raw["pads"]:
            dx = (p["x"] - raw["x"]) * 0.0254
            dy = (p["y"] - raw["y"]) * 0.0254
            rx, ry = rot_xy(dx, dy, pl["rot"])
            cx, cy = pl["x"] + rx, pl["y"] + ry
            shape = p["pad"]
            w = shape[1] * 0.0254
            h = shape[2] * 0.0254
            if round(pl["rot"]) % 180 == 90:
                w, h = h, w
            pads.append({
                "n": str(p["n"]), "net": p.get("net") or "",
                "bbox": [round(cx - w / 2, 4), round(cy - h / 2, 4), round(cx + w / 2, 4), round(cy + h / 2, 4)],
            })
        components[ref] = {"x": pl["x"], "y": pl["y"], "rot": pl["rot"], "pads": pads}
    return {
        "schema": "lceda-pcb-geometry-snapshot-v1", "units": "mm", "source": "planned-from-spec",
        "projectUuid": spec.get("project", {}).get("projectUuid"),
        "board": {"minX": 0.0, "minY": 0.0, "maxX": spec["board"]["width"], "maxY": spec["board"]["height"]},
        "components": components,
        "holes": holes,
        "texts": [], "hiddenAttrCount": 0,
        "strings": [], "vias": [], "solderMaskOpenings": [],
    }


def main() -> int:
    if len(sys.argv) != 5:
        print(__doc__, file=sys.stderr)
        return 2
    spec = read(sys.argv[1])
    imported = read(sys.argv[2])
    # Accept both raw snapshot and {ok,value} probe envelope.
    if isinstance(imported, dict) and isinstance(imported.get("value"), list):
        imported = imported["value"]
    holes_doc = read(sys.argv[3])
    if isinstance(holes_doc, dict):
        holes_doc = holes_doc.get("value", holes_doc)
    holes = holes_doc.get("holes", [])
    out = build(spec, imported, holes)
    Path(sys.argv[4]).write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"planned geometry snapshot written: {sys.argv[4]} ({len(out['components'])} components)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
