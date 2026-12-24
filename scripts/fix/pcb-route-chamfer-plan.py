#!/usr/bin/env python3
"""Plan 45-degree chamfers for arbitrary-angle degree-2 PCB route corners.

Generic offline repair planner for any project's PCB routing geometry.  It
reads a live-readback geometry JSON (schema lceda-pcb-routing-geometry-v1, or
any object with a ``lines`` list of ``id/net/layer/x1/y1/x2/y2/w``) and a
``pcb-route-geometry-audit.py`` report.  For every
``ROUTE_SHARP_LINE_CORNER`` it shortens each adjacent original line by
``cut = min(cap, 0.45 * line_length)`` at that corner and adds a diagonal of
the same net/layer/width between the two cut points.  Works for 90 degrees and
acute turns (51.34/66.04 degrees etc.); it does not hard-code a project,
coordinates, or the old 90-degree-only limitation.

Usage:
  python scripts/fix/pcb-route-chamfer-plan.py <geometry.json> <geometry-audit.json> <out-plan.json> [cap_mm]

The plan lists ``replaced`` (same ``id`` fields as input, with corrected
endpoints and ``oldId``) and ``added`` diagonal lines.  It is strictly offline:
apply the replacement to the target (remove old IDs, create shortened lines +
diagonals, save, re-pour, re-audit).  Geometry/DRC/pour must be revalidated by
the caller.  Non-orthogonal new segments must stay under the geometry audit's
``maxShortMm``; this planner only cuts existing edges.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path


def _load(path):
    data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    return data.get("value", data) if isinstance(data, dict) and "value" in data else data


def plan_chamfer(geometry, audit, cap_mm=0.25, source_geometry="", source_audit=""):
    """Return a ``pcb-route-chamfer-plan/v1`` dict.  Inputs are not mutated."""
    lines = {str(line["id"]): dict(line) for line in geometry.get("lines", [])}
    sharp = [e for e in audit.get("errors", []) if e.get("code") == "ROUTE_SHARP_LINE_CORNER"]
    cuts = {}
    corners = []
    for error in sharp:
        detail = error.get("detail") or {}
        ids = [str(i) for i in detail.get("ids", [])]
        if len(ids) != 2 or ids[0] == ids[1]:
            raise ValueError(f"ROUTE_SHARP_LINE_CORNER needs 2 distinct line ids: {ids}")
        cx, cy = float(detail["x"]), float(detail["y"])
        ends = []
        for lid in ids:
            if lid not in lines:
                raise ValueError(f"corner references missing line {lid}")
            line = lines[lid]
            d1 = math.hypot(line["x1"] - cx, line["y1"] - cy)
            d2 = math.hypot(line["x2"] - cx, line["y2"] - cy)
            if min(d1, d2) > 0.005:
                raise ValueError(f"corner not at line endpoint: {lid} ({cx},{cy}) d={d1:.4f}/{d2:.4f}")
            idx = 0 if d1 <= d2 else 1
            length = math.hypot(line["x2"] - line["x1"], line["y2"] - line["y1"])
            if length <= 1e-9:
                raise ValueError(f"zero-length line {lid}")
            ends.append((lid, idx, length))
        cut = min([float(cap_mm)] + [0.45 * item[2] for item in ends])
        if cut < 0.04:
            raise ValueError(f"cut too small ({cut:.4f}mm) for corner {ids}")
        for lid, idx, _ in ends:
            cuts[(lid, idx)] = min(cuts.get((lid, idx), float("inf")), cut)
        corners.append({
            "net": detail.get("net"), "layer": int(detail.get("layer", 0)),
            "x": cx, "y": cy, "turnDeg": float(detail.get("turnDeg", 0)),
            "ids": ids, "cutMm": round(cut, 4),
        })

    replaced, added = [], []
    for lid, line in lines.items():
        x1, y1, x2, y2 = (float(line[k]) for k in ("x1", "y1", "x2", "y2"))
        length = math.hypot(x2 - x1, y2 - y1)
        ux, uy = (x2 - x1) / length, (y2 - y1) / length
        c1, c2 = cuts.get((lid, 0), 0.0), cuts.get((lid, 1), 0.0)
        if c1 + c2 > length - 0.01:
            raise ValueError(f"cuts overlap on line {lid}: len={length} cuts=({c1},{c2})")
        if not (c1 or c2):
            continue
        item = dict(line)
        item.update(
            x1=round(x1 + ux * c1, 4), y1=round(y1 + uy * c1, 4),
            x2=round(x2 - ux * c2, 4), y2=round(y2 - uy * c2, 4),
            oldId=lid,
        )
        replaced.append(item)

    for index, error in enumerate(sharp):
        detail = error["detail"]
        cx, cy = float(detail["x"]), float(detail["y"])
        ids = [str(i) for i in detail["ids"]]
        pts = []
        for lid in ids:
            line = lines[lid]
            idx = 0 if math.hypot(line["x1"] - cx, line["y1"] - cy) <= math.hypot(line["x2"] - cx, line["y2"] - cy) else 1
            ox, oy = (line["x1"], line["y1"]) if idx == 0 else (line["x2"], line["y2"])
            tx, ty = (line["x2"], line["y2"]) if idx == 0 else (line["x1"], line["y1"])
            length = math.hypot(tx - ox, ty - oy)
            cut = cuts[(lid, idx)]
            pts.append((round(ox + (tx - ox) * cut / length, 4), round(oy + (ty - oy) * cut / length, 4)))
        a, b = lines[ids[0]], lines[ids[1]]
        if (abs(float(a["w"]) - float(b["w"])) > 1e-6 or a.get("net") != b.get("net")
                or int(a.get("layer", 0)) != int(b.get("layer", 0))):
            raise ValueError(f"corner primitives differ in net/layer/width: {ids}")
        added.append({
            "id": f"chamfer:{index}", "net": a["net"], "layer": int(a["layer"]),
            "x1": pts[0][0], "y1": pts[0][1], "x2": pts[1][0], "y2": pts[1][1],
            "w": float(a["w"]),
        })

    return {
        "schema": "pcb-route-chamfer-plan/v1",
        "sourceGeometry": str(source_geometry),
        "sourceAudit": str(source_audit),
        "capMm": float(cap_mm),
        "originalLineCount": len(lines),
        "sharpCorners": len(sharp),
        "replacedCount": len(replaced),
        "addedCount": len(added),
        "afterLineCount": len(lines) + len(added),
        "countsBefore": geometry.get("counts"),
        "corners": corners,
        "replaced": replaced,
        "added": added,
    }


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if len(argv) < 3 or len(argv) > 4:
        raise SystemExit("usage: pcb-route-chamfer-plan.py <geometry.json> <geometry-audit.json> <out-plan.json> [cap_mm]")
    geo_path, audit_path, out_path = argv[:3]
    cap = float(argv[3]) if len(argv) == 4 else 0.25
    geometry, audit = _load(geo_path), _load(audit_path)
    plan = plan_chamfer(geometry, audit, cap, geo_path, audit_path)
    Path(out_path).write_text(json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({
        "schema": plan["schema"], "sharpCorners": plan["sharpCorners"],
        "replaced": plan["replacedCount"], "added": plan["addedCount"],
        "afterLineCount": plan["afterLineCount"],
        "cuts": sorted({round(c["cutMm"], 3) for c in plan["corners"]}),
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
