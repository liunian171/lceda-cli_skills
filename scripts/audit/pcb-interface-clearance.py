#!/usr/bin/env python3
"""Directional interface clearance for G4a-v2 (P-05b trial, L-091).

For every component pair, determine the approach axis from anchor delta; for each
component take the OUTERMOST facing material on that side (silk ink extent vs pad
copper extent). Then compare:
  both sides silk -> silk ink to silk ink
  one side silk, one side pad -> silk ink to pad copper
  both sides pad -> pad copper to pad copper
This avoids treating a library outline inside a protruding pad row (e.g. U1 pads
outside its module body outline) as the facing material.

Inputs:
  design/pcb-g4a/29-footprint-silk-audit.json  (silkSegments, from embedded FOOTPRINT layer3)
  design/pcb-g4a/geometry-snapshot-v2-actual.json (actual pad AABBs)
  rules/pcb-placement-rules.yaml rules.P-05b (min_clearance_mm / green_clearance_mm)
Output: design/pcb-g4a/30-interface-clearance-v2.json
"""
from __future__ import annotations

import collections
import json
import math
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
PCBG = ROOT / "design" / "pcb-g4a"
EPS = 1e-9


def seg_seg_dist(a, b, c, d):
    def orient(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])

    def onseg(p, q, r):
        return min(p[0], q[0]) - 1e-9 <= r[0] <= max(p[0], q[0]) + 1e-9 and min(p[1], q[1]) - 1e-9 <= r[1] <= max(p[1], q[1]) + 1e-9

    o1, o2, o3, o4 = orient(a, b, c), orient(a, b, d), orient(c, d, a), orient(c, d, b)
    if ((o1 > 1e-12 and o2 < -1e-12) or (o1 < -1e-12 and o2 > 1e-12)) and ((o3 > 1e-12 and o4 < -1e-12) or (o3 < -1e-12 and o4 > 1e-12)):
        return 0.0
    if abs(o1) < 1e-9 and onseg(a, b, c): return 0.0
    if abs(o2) < 1e-9 and onseg(a, b, d): return 0.0
    if abs(o3) < 1e-9 and onseg(c, d, a): return 0.0
    if abs(o4) < 1e-9 and onseg(c, d, b): return 0.0

    def pt_seg(p, u, v):
        dx, dy = v[0] - u[0], v[1] - u[1]
        L = dx * dx + dy * dy
        if L < 1e-18:
            return math.hypot(p[0] - u[0], p[1] - u[1])
        t = max(0.0, min(1.0, ((p[0] - u[0]) * dx + (p[1] - u[1]) * dy) / L))
        return math.hypot(p[0] - (u[0] + t * dx), p[1] - (u[1] + t * dy))

    return min(pt_seg(a, c, d), pt_seg(b, c, d), pt_seg(c, a, b), pt_seg(d, a, b))


def rect_gap(a, b):
    dx = max(a[0] - b[2], b[0] - a[2], 0.0)
    dy = max(a[1] - b[3], b[1] - a[3], 0.0)
    return math.hypot(dx, dy)


def seg_rect_dist(a, b, r):
    def inside(p):
        return r[0] - 1e-9 <= p[0] <= r[2] + 1e-9 and r[1] - 1e-9 <= p[1] <= r[3] + 1e-9

    if inside(a) or inside(b):
        return 0.0
    corners = [(r[0], r[1]), (r[2], r[1]), (r[2], r[3]), (r[0], r[3])]
    edges = list(zip(corners, corners[1:] + corners[:1]))
    return min(seg_seg_dist(a, b, c, d) for c, d in edges)


def main() -> int:
    audit_path = Path(sys.argv[1]) if len(sys.argv) > 1 else PCBG / "29-footprint-silk-audit.json"
    snap_path = Path(sys.argv[2]) if len(sys.argv) > 2 else PCBG / "geometry-snapshot-v2-actual.json"
    out_path = Path(sys.argv[3]) if len(sys.argv) > 3 else PCBG / "30-interface-clearance-v2.json"
    audit = json.loads(audit_path.read_text(encoding="utf-8-sig"))
    snap = json.loads(snap_path.read_text(encoding="utf-8-sig"))
    if "value" in snap:
        snap = snap["value"]
    rules = yaml.safe_load((ROOT / "rules" / "pcb-placement-rules.yaml").read_text(encoding="utf-8"))
    p05b = rules["rules"]["P-05b"]
    min_clr = float(p05b["min_clearance_mm"])
    green = float(p05b["green_clearance_mm"])

    silk_by_ref = collections.defaultdict(list)
    for s in audit["silkSegments"]:
        silk_by_ref[s["ref"]].append(s)
    comps = snap["components"]
    pads_by_ref = {ref: [{"n": str(p["n"]), "net": p["net"], "bbox": p["bbox"]} for p in c["pads"]] for ref, c in comps.items()}

    def pad_box(p):
        return p["bbox"]

    def silk_boxes(s):
        ax, ay = s["a"]; bx, by = s["b"]; hw = s["w"] / 2
        return [min(ax, bx) - hw, min(ay, by) - hw, max(ax, bx) + hw, max(ay, by) + hw]

    def full_extent(ref):
        boxes = [pad_box(p) for p in pads_by_ref[ref]] + [silk_boxes(s) for s in silk_by_ref.get(ref, [])]
        return [min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes)]

    def facing(ref, side, axis, lo, hi):
        """Outermost facing material inside the pair's perpendicular projection band."""
        perp = 1 if axis == "x" else 0  # band is on y for horizontal approach, on x for vertical
        # Pads whose perpendicular projection overlaps the band.
        pboxes = [pad_box(p) for p in pads_by_ref[ref] if pad_box(p)[perp] <= hi + 1e-9 and pad_box(p)[perp + 2] >= lo - 1e-9]
        if not pboxes:
            pboxes = [pad_box(p) for p in pads_by_ref[ref]]
        # Silk ink segments whose perpendicular projection overlaps the band.
        sboxes = [silk_boxes(s) for s in silk_by_ref.get(ref, []) if silk_boxes(s)[perp] <= hi + 1e-9 and silk_boxes(s)[perp + 2] >= lo - 1e-9]
        pads = [{"n": p["n"], "net": p["net"], "bbox": pad_box(p)} for p in pads_by_ref[ref] if pad_box(p)[perp] <= hi + 1e-9 and pad_box(p)[perp + 2] >= lo - 1e-9]
        if not pads:
            pads = pads_by_ref[ref]
        if side in ("right", "top"):
            pe = max((b[2] if side == "right" else b[3]) for b in pboxes)
            se = max((b[2] if side == "right" else b[3]) for b in sboxes) if sboxes else None
        else:
            pe = min((b[0] if side == "left" else b[1]) for b in pboxes)
            se = min((b[0] if side == "left" else b[1]) for b in sboxes) if sboxes else None
        if se is None:
            return {"object": "pad", "pad_extent_mm": round(pe, 4), "silk_extent_mm": None, "band_mm": [round(lo, 4), round(hi, 4)]}
        outer_silk = se > pe + 1e-6 if side in ("right", "top") else se < pe - 1e-6
        return {"object": "silk" if outer_silk else "pad", "pad_extent_mm": round(pe, 4), "silk_extent_mm": round(se, 4), "band_mm": [round(lo, 4), round(hi, 4)]}

    def silk_pad(ref_silk, ref_pad):
        best = (1e9, None, None)
        for s in silk_by_ref[ref_silk]:
            for p in pads_by_ref[ref_pad]:
                c = seg_rect_dist(s["a"], s["b"], p["bbox"]) - s["w"] / 2
                if c < best[0]:
                    best = (c, s["prim"], p)
        return best

    def silk_silk(ref_a, ref_b):
        best = (1e9, None, None)
        for a in silk_by_ref[ref_a]:
            for b in silk_by_ref[ref_b]:
                c = seg_seg_dist(a["a"], a["b"], b["a"], b["b"]) - (a["w"] + b["w"]) / 2
                if c < best[0]:
                    best = (c, a["prim"], b["prim"])
        return best

    def pad_pad(ref_a, ref_b):
        best = (1e9, None, None)
        for a in pads_by_ref[ref_a]:
            for b in pads_by_ref[ref_b]:
                c = rect_gap(a["bbox"], b["bbox"])
                if c < best[0]:
                    best = (c, a, b)
        return best

    def bucket(c):
        if c < -1e-6:
            return "overlap"
        if c < min_clr - 1e-6:
            return "gap_0_to_min"
        if c < green - 1e-6:
            return "between_min_and_green"
        return "at_or_above_green"

    def verdict(c):
        if c < min_clr - 1e-6:
            return "ERROR_below_min"
        if c < green - 1e-6:
            return "WARN_near_green"
        return "OK_at_or_above_green"

    refs = sorted(comps)
    pairs = []
    for i, a in enumerate(refs):
        for b in refs[i + 1:]:
            ax, ay = comps[a]["x"], comps[a]["y"]
            bx, by = comps[b]["x"], comps[b]["y"]
            dx, dy = bx - ax, by - ay
            if abs(dx) >= abs(dy):
                axis = "x"
                side_a, side_b = ("right", "left") if dx >= 0 else ("left", "right")
                ea, eb = full_extent(a), full_extent(b)
                lo, hi = max(ea[1], eb[1]), min(ea[3], eb[3])
            else:
                axis = "y"
                side_a, side_b = ("top", "bottom") if dy >= 0 else ("bottom", "top")
                ea, eb = full_extent(a), full_extent(b)
                lo, hi = max(ea[0], eb[0]), min(ea[2], eb[2])
            if hi < lo - 1e-6:
                # No projection overlap: fall back to whole side extents (diagonal pair).
                lo, hi = (-1e9, 1e9) if axis == "x" else (-1e9, 1e9)
            fa, fb = facing(a, side_a, axis, lo, hi), facing(b, side_b, axis, lo, hi)
            kinds = {fa["object"], fb["object"]}
            if kinds == {"silk"}:
                c, da, db = silk_silk(a, b)
                interface = "silk-silk"
                detail = {"silkPrimA": da, "silkPrimB": db}
            elif kinds == {"pad"}:
                c, da, db = pad_pad(a, b)
                interface = "pad-pad"
                detail = {"padA": f"{a}.{da['n']}({da['net']})", "padB": f"{b}.{db['n']}({db['net']})"}
            elif fa["object"] == "silk":
                c, da, db = silk_pad(a, b)
                interface = "silk-pad"
                detail = {"silkRef": a, "silkPrim": da, "padRef": b, "padPin": db["n"], "net": db["net"]}
            else:
                c, da, db = silk_pad(b, a)
                interface = "pad-silk"
                detail = {"padRef": a, "padPin": db["n"], "net": db["net"], "silkRef": b, "silkPrim": da}
            pairs.append({
                "a": a, "b": b, "axis": axis, "sideA": side_a, "sideB": side_b,
                "faceA": fa, "faceB": fb, "interface": interface,
                "clearance_mm": round(c, 4), "bucket": bucket(c), "verdict": verdict(c),
                "detail": detail,
            })
    relevant = [p for p in pairs if p["clearance_mm"] < green - 1e-6]
    error_pairs = [p for p in pairs if p["clearance_mm"] < min_clr - 1e-6]
    warn_pairs = [p for p in pairs if min_clr - 1e-6 <= p["clearance_mm"] < green - 1e-6]
    out = {
        "method": "P-05b directional interface trial: approach axis by anchor delta; per side compare outermost facing material (silk ink extent vs pad copper extent); both silk→silk-silk, one silk→silk-pad, both pad→pad-pad; clearance = ink boundary to object boundary (AABB pads); ink = centerline±w/2",
        "note": "trial audit only; P-05b not yet wired into pcb-preflight.js; own footprint silk is informational only",
        "thresholds": {"min_clearance_mm": min_clr, "green_clearance_mm": green, "status": p05b.get("status")},
        "component_pair_count": len(pairs),
        "summary": {
            "error_below_min_pairs": len(error_pairs),
            "warn_between_min_and_green_pairs": len(warn_pairs),
            "at_or_above_green_pairs": len(pairs) - len(error_pairs) - len(warn_pairs),
            "error_by_interface": dict(collections.Counter(p["interface"] for p in error_pairs)),
            "warn_by_interface": dict(collections.Counter(p["interface"] for p in warn_pairs)),
            "error_bucket_counts": dict(collections.Counter(p["bucket"] for p in error_pairs)),
        },
        "error_pairs": sorted(error_pairs, key=lambda p: p["clearance_mm"]),
        "warn_pairs": sorted(warn_pairs, key=lambda p: p["clearance_mm"]),
        "near_pairs_below_green": sorted(relevant, key=lambda p: p["clearance_mm"]),
    }
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("thresholds", min_clr, green)
    print("summary", json.dumps(out["summary"], ensure_ascii=False))
    print("\nERROR pairs (<0.15):")
    for p in out["error_pairs"]:
        print(f" {p['a']}({p['sideA']}:{p['faceA']['object']}) <-> {p['b']}({p['sideB']}:{p['faceB']['object']}): {p['interface']} {p['clearance_mm']}mm {p['bucket']} detail={p['detail']}")
    print("\nWARN pairs (0.15-0.20):")
    for p in out["warn_pairs"]:
        print(f" {p['a']}({p['sideA']}:{p['faceA']['object']}) <-> {p['b']}({p['sideB']}:{p['faceB']['object']}): {p['interface']} {p['clearance_mm']}mm")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
