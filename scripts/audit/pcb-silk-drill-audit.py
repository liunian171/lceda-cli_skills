#!/usr/bin/env python3
"""Read-only P-05b addendum: footprint silk ink (layer 3) vs drilled holes.

Inputs:
  silk_audit.json  output of pcb-footprint-silk-audit.py (silkSegments, mm)
  drills.json      raw CLI envelope of pcb_DrillProbe: [{ref, pins:[{n,x,y,hole:[type,...]}]}]
  geometry.json    PCB geometry snapshot (holes[] = NPTH mounting holes, mm)
  out.json         report path

hole arrays from getAllPinsByPrimitiveId are in mil: ROUND diameter; SLOT width/length.
Slots are conservatively bounded by their largest dimension. Cross-component and
board-hole collisions below 0.15mm are ERROR; 0.15..0.20mm WARN; >=0.20 green.
"""
from __future__ import annotations
import argparse, json, math
from pathlib import Path

MM = 0.0254


def seg_point_distance(a, b, p):
    dx, dy = b[0] - a[0], b[1] - a[1]
    l2 = dx * dx + dy * dy
    if l2 < 1e-15:
        return math.hypot(p[0] - a[0], p[1] - a[1])
    t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / l2))
    return math.hypot(p[0] - (a[0] + t * dx), p[1] - (a[1] + t * dy))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("silk_audit")
    ap.add_argument("drills")
    ap.add_argument("geometry")
    ap.add_argument("out")
    ap.add_argument("--min", type=float, default=0.15)
    ap.add_argument("--green", type=float, default=0.20)
    a = ap.parse_args()
    silk = json.loads(Path(a.silk_audit).read_text(encoding="utf-8"))["silkSegments"]
    probe_path = Path(a.drills)
    probe = json.loads(probe_path.read_text(encoding="utf-8"))
    probe = probe.get("value", probe)
    geo = json.loads(Path(a.geometry).read_text(encoding="utf-8")).get("value", {})
    drills = []
    for comp in probe:
        for p in comp.get("pins", []):
            hole = p.get("hole")
            if not hole:
                continue
            typ, v1, *rest = hole
            dims = [float(v1)] + [float(x) for x in rest if isinstance(x, (int, float))]
            radius = (dims[0] / 2 if typ == "ROUND" else max(dims) / 2) * MM
            drills.append(dict(owner=comp["ref"], pin=p["n"], x=p["x"], y=p["y"], r=radius, type=typ))
    for h in geo.get("holes", []):
        drills.append(dict(owner="BOARD", pin=h["id"], x=h["x"], y=h["y"], r=h["diameter"] / 2, type="NPTH"))
    pairs = []
    for s in silk:
        for d in drills:
            clearance = seg_point_distance(s["a"], s["b"], (d["x"], d["y"])) - s["w"] / 2 - d["r"]
            if clearance < a.green - 1e-6:
                pairs.append(dict(silkRef=s["ref"], silkPrim=s["prim"], drillOwner=d["owner"], drillPin=d["pin"],
                                  drillType=d["type"], clearanceMm=round(clearance, 4),
                                  verdict="ERROR" if clearance < a.min - 1e-6 else "WARN",
                                  crossOwner=(s["ref"] != d["owner"])))
    pairs.sort(key=lambda p: p["clearanceMm"])
    errs = [p for p in pairs if p["verdict"] == "ERROR"]; warns = [p for p in pairs if p["verdict"] == "WARN"]
    out = dict(method="silk ink boundary (centerline - w/2) to drill wall (circle; SLOT max-dimension conservative)",
               thresholds=dict(min_mm=a.min, green_mm=a.green), drill_count=len(drills),
               summary=dict(errors=len(errs), warnings=len(warns), green=len(silk) * len(drills) - len(pairs)),
               error_pairs=errs, warn_pairs=warns)
    Path(a.out).write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(out["summary"], ensure_ascii=False))
    return 0 if not errs else 1


if __name__ == "__main__":
    raise SystemExit(main())
