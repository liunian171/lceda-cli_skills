#!/usr/bin/env python3
"""Read-only audit: footprint silkscreen strokes (Top layer 3 and Bottom layer 4) vs copper pads / other silk.

Why: P-05 only checked visible attribute text. EDA stores footprint silkscreen as
POLY primitives inside each FOOTPRINT document embedded in .epcb2; they are not
returned by pcb_PrimitiveLine.getAll(). This script reads them, transforms local
mil geometry to board mm with each component's (x,y,angle), and computes the
shortest Euclidean distance from the stroke INK boundary to pad copper AABBs.

Convention:
  centerline_dist = shortest distance between stroke centerline segment and pad rect
  clearance       = centerline_dist - stroke_width/2
  clearance < 0   = ink overlaps copper; clearance == 0 = touches.
Pad geometry here is the actual readback pad AABB (conservative outer envelope).

Usage:
  python scripts/audit/pcb-footprint-silk-audit.py [.epcb2] [geometry-snapshot.json] [out.json]
"""
from __future__ import annotations

import collections
import json
import math
import sys
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parents[2]
MM = 0.0254


def load_docs(path: Path):
    docs, cur = [], None
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if "||" not in line:
            continue
        a, b = line.split("||", 1)
        b = b.rstrip("|").strip()
        h = json.loads(a)
        if not b.strip("|").strip():
            # Project-local footprint edits leave tombstone lines: header||| (empty body).
            continue
        body = json.loads(b)
        if h.get("type") == "DOCHEAD":
            cur = {"docType": body.get("docType"), "uuid": body.get("uuid"), "records": []}
            docs.append(cur)
        elif cur is not None:
            cur["records"].append((h.get("type"), h.get("id"), body))
    return docs


def actual_silk_layer(component):
    """Map embedded library silk (always local layerId=3) to actual board side.

    Raw ``COMPONENT.layerId`` is 1 for Top and 2 for Bottom.  A bottom-mounted
    component carries that same library stroke on the Bottom Silkscreen (4).
    """
    return 4 if int(component.get("layerId", 1) or 1) == 2 else 3


def pad_exposed_on_side(pad_layer, silk_layer):
    """True when a copper pad opening is on the same side as the silk stroke."""
    pl = int(pad_layer or 1)
    return (int(silk_layer) == 3 and pl in (1, 12)) or (int(silk_layer) == 4 and pl in (2, 12))


def rot(x, y, deg):
    a = math.radians(deg % 360)
    c, s = math.cos(a), math.sin(a)
    return x * c - y * s, x * s + y * c


def circle_segs(cx, cy, r, n=48):
    pts = [(cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n)) for i in range(n + 1)]
    return list(zip(pts, pts[1:]))


def parse_path(path):
    """Footprint POLY path forms: [x,y,'L', x,y, x,y,...], [x,y,'ARC',sweep,x,y], ['CIRCLE',cx,cy,r]."""
    if path and path[0] == "CIRCLE":
        return circle_segs(path[1], path[2], path[3])
    segs = []
    x, y = path[0], path[1]
    k = 2
    while k < len(path):
        cmd = path[k]
        k += 1
        if cmd == "L":
            while k < len(path) and not isinstance(path[k], str):
                nx, ny = path[k], path[k + 1]
                k += 2
                segs.append(((x, y), (nx, ny)))
                x, y = nx, ny
        elif cmd == "ARC":
            sweep = float(path[k])
            nx, ny = path[k + 1], path[k + 2]
            k += 3
            sx, sy, ex, ey = x, y, nx, ny
            mx, my = (sx + ex) / 2, (sy + ey) / 2
            dx, dy = ex - sx, ey - sy
            chord = math.hypot(dx, dy)
            if abs(sweep) < 1e-9 or chord < 1e-9:
                segs.append(((sx, sy), (ex, ey)))
            else:
                r = chord / (2 * math.sin(math.radians(abs(sweep)) / 2))
                h = math.sqrt(max(0.0, r * r - (chord / 2) ** 2))
                ux, uy = dx / chord, dy / chord
                px, py = -uy, ux
                best = None
                for sign in (1, -1):
                    cx, cy = mx + sign * px * h, my + sign * py * h
                    a0 = math.atan2(sy - cy, sx - cx)
                    a1 = math.atan2(ey - cy, ex - cx)
                    delta = (a1 - a0 + math.pi) % (2 * math.pi) - math.pi
                    if abs(math.degrees(delta) - sweep) < 2:
                        best = (cx, cy, a0, a0 + math.radians(sweep), r)
                if best is None:
                    segs.append(((sx, sy), (ex, ey)))
                else:
                    cx, cy, a0, a1, rr = best
                    prev = (sx, sy)
                    for j in range(1, 9):
                        ang = a0 + (a1 - a0) * j / 8
                        np = (cx + rr * math.cos(ang), cy + rr * math.sin(ang))
                        segs.append((prev, np))
                        prev = np
            x, y = nx, ny
        else:
            raise ValueError(f"unknown path command {cmd!r}")
    return segs


def world(comp, pt):
    x, y = comp["x"] * MM, comp["y"] * MM
    rx, ry = rot(pt[0] * MM, pt[1] * MM, comp.get("angle", 0))
    return (x + rx, y + ry)


def pt_in(p, r):
    return r[0] - 1e-9 <= p[0] <= r[2] + 1e-9 and r[1] - 1e-9 <= p[1] <= r[3] + 1e-9


def orient(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def onseg(a, b, p):
    return min(a[0], b[0]) - 1e-9 <= p[0] <= max(a[0], b[0]) + 1e-9 and min(a[1], b[1]) - 1e-9 <= p[1] <= max(a[1], b[1]) + 1e-9


def seg_inter(a, b, c, d):
    o1, o2, o3, o4 = orient(a, b, c), orient(a, b, d), orient(c, d, a), orient(c, d, b)
    if ((o1 > 1e-12 and o2 < -1e-12) or (o1 < -1e-12 and o2 > 1e-12)) and ((o3 > 1e-12 and o4 < -1e-12) or (o3 < -1e-12 and o4 > 1e-12)):
        return True
    if abs(o1) < 1e-9 and onseg(a, b, c): return True
    if abs(o2) < 1e-9 and onseg(a, b, d): return True
    if abs(o3) < 1e-9 and onseg(c, d, a): return True
    if abs(o4) < 1e-9 and onseg(c, d, b): return True
    return False


def pt_seg(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    L = dx * dx + dy * dy
    if L < 1e-18:
        return math.hypot(p[0] - a[0], p[1] - a[1])
    t = max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L))
    return math.hypot(p[0] - (a[0] + t * dx), p[1] - (a[1] + t * dy))


def seg_seg(a, b, c, d):
    if seg_inter(a, b, c, d):
        return 0.0
    return min(pt_seg(a, c, d), pt_seg(b, c, d), pt_seg(c, a, b), pt_seg(d, a, b))


def seg_rect(a, b, r):
    if pt_in(a, r) or pt_in(b, r):
        return 0.0
    corners = [(r[0], r[1]), (r[2], r[1]), (r[2], r[3]), (r[0], r[3])]
    edges = list(zip(corners, corners[1:] + corners[:1]))
    for c, d in edges:
        if seg_inter(a, b, c, d):
            return 0.0
    return min(seg_seg(a, b, c, d) for c, d in edges)


def main() -> int:
    root = ROOT
    epcb = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(r"D:\666WorkSpace\LCEDA_WorkSpace\ESP32-C3 最小系统板 · 原理图\pcb\PCB1.epcb2")
    snap_path = Path(sys.argv[2]) if len(sys.argv) > 2 else root / "design" / "pcb-g4a" / "geometry-snapshot-v2-actual.json"
    out_path = Path(sys.argv[3]) if len(sys.argv) > 3 else root / "design" / "pcb-g4a" / "29-footprint-silk-audit.json"
    docs = load_docs(epcb)
    fps = {d["uuid"]: d for d in docs if d["docType"] == "FOOTPRINT"}
    pcb = next(d for d in docs if d["docType"] == "PCB")
    comps, attrs = {}, {}
    for t, i, b in pcb["records"]:
        if t == "COMPONENT": comps[i] = b
        if t == "ATTR": attrs[(b.get("parentId"), b.get("key"))] = b
    silk = []
    for cid, comp in comps.items():
        ref = attrs.get((cid, "Designator"), {}).get("value")
        fpuid = attrs.get((cid, "Footprint"), {}).get("value")
        side_layer = actual_silk_layer(comp)
        for t, i, b in fps[fpuid]["records"]:
            if t == "POLY" and b.get("layerId") == 3:
                w = b.get("width", 0) * MM
                for a, bb in parse_path(b["path"]):
                    silk.append({"ref": ref, "id": i, "a": world(comp, a), "b": world(comp, bb), "w": w, "layer": side_layer})
    snap = json.loads(snap_path.read_text(encoding="utf-8-sig"))
    if "value" in snap:
        snap = snap["value"]
    pads = []
    for ref, c in snap["components"].items():
        for p in c["pads"]:
            pads.append({"ref": ref, "n": str(p["n"]), "net": p["net"], "bbox": p["bbox"],
                         "layer": int(p.get("layer", 1) or 1)})
    rules_path = root / "rules" / "pcb-placement-rules.yaml"
    try:
        rules = yaml.safe_load(rules_path.read_text(encoding="utf-8"))
        p05b = rules["rules"]["P-05b"]
        min_clr = float(p05b["min_clearance_mm"])
        green_clr = float(p05b["green_clearance_mm"])
        trial_name = p05b.get("status", "provisional")
    except Exception:
        min_clr, green_clr, trial_name = 0.15, 0.20, "default(no P-05b in yaml)"
    rows, overlaps = [], []
    for s in silk:
        for p in pads:
            if not pad_exposed_on_side(p.get("layer", 1), s["layer"]):
                continue
            clr = seg_rect(s["a"], s["b"], p["bbox"]) - s["w"] / 2
            rows.append((clr, s, p))
            if clr < -1e-6:
                overlaps.append((clr, s, p))
    ovset = collections.defaultdict(list)
    for clr, s, p in overlaps:
        ovset[(s["ref"], s["id"], p["ref"], p["n"], p["net"])].append(clr)
    pair = {}
    for clr, s, p in rows:
        key = (s["ref"], p["ref"])
        if key not in pair or clr < pair[key][0]:
            pair[key] = (clr, s["id"], p["n"], p["net"])
    # cross-component only: min clearance per unique (silk owner primitive -> other pad pin)
    cross_pad = {}
    self_min = {}
    for clr, s, p in rows:
        if s["ref"] == p["ref"]:
            k = s["ref"]
            if k not in self_min or clr < self_min[k][0]:
                self_min[k] = (clr, s["id"], p["n"], p["net"])
        else:
            k = (s["ref"], s["id"], p["ref"], p["n"], p["net"])
            if k not in cross_pad or clr < cross_pad[k]:
                cross_pad[k] = clr
    # silk vs silk, different components, same layer
    ss, ssover = [], []
    for i in range(len(silk)):
        for j in range(i + 1, len(silk)):
            a, b = silk[i], silk[j]
            if a["ref"] == b["ref"]:
                continue
            if a.get("layer", 3) != b.get("layer", 3):
                continue
            clr = seg_seg(a["a"], a["b"], b["a"], b["b"]) - (a["w"] + b["w"]) / 2
            if clr < 0.30:
                ss.append((clr, a, b))
            if clr < -1e-6:
                ssover.append((clr, a, b))
    pairss = {}
    for clr, a, b in ss:
        key = tuple(sorted([a["ref"], b["ref"]]))
        if key not in pairss or clr < pairss[key][0]:
            pairss[key] = (clr, a["ref"], a["id"], b["ref"], b["id"])
    def classify(c):
        if c < -1e-6:
            return "overlap_below_zero"
        if c < min_clr - 1e-6:
            return "gap_below_min"
        if c < green_clr - 1e-6:
            return "between_min_and_green"
        return "ok_at_or_above_green"

    def bucket(c):
        if c < -1e-6:
            return "overlap"
        if c < min_clr - 1e-6:
            return "gap_0_to_min"
        if c < green_clr - 1e-6:
            return "between_min_and_green"
        return "at_or_above_green"

    pad_cross_list = [
        {"silkRef": k[0], "silkPrim": k[1], "padRef": k[2], "padPin": k[3], "net": k[4], "clearanceMm": round(c, 4), "verdict": classify(c), "bucket": bucket(c)}
        for k, c in sorted(cross_pad.items(), key=lambda kv: kv[1])
    ]
    silk_pair_list = [
        {"pair": list(k), "clearanceMm": round(v[0], 4), "a": [v[1], v[2]], "b": [v[3], v[4]], "verdict": classify(v[0]), "bucket": bucket(v[0])}
        for k, v in sorted(pairss.items(), key=lambda kv: kv[1][0])
    ]
    self_list = [
        {"ref": ref, "selfFootprintMinSilkToOwnPadMm": round(v[0], 4), "silkPrim": v[1], "padPin": v[2], "net": v[3]}
        for ref, v in sorted(self_min.items())
    ]
    # unique overlapping segment-pair count (not just primitive pairs)
    out = {
        "source": "PCB1.epcb2 embedded FOOTPRINT docs (POLY layerId=3 library silk mapped to actual top layer 3 or bottom layer 4 from component instance layer) + actual geometry snapshot pads",
        "method": "ink_boundary_to_copper_AABB_clearance = centerline_distance - stroke_width/2; negative = overlap; pad AABB outer envelope",
        "line_widths_mm": sorted(set(round(s["w"], 4) for s in silk)),
        "silk_segment_count": len(silk),
        "silkSegments": [
            {"ref": s["ref"], "prim": s["id"], "w": round(s["w"], 4), "layer": s.get("layer", 3),
             "a": [round(s["a"][0], 4), round(s["a"][1], 4)], "b": [round(s["b"][0], 4), round(s["b"][1], 4)]}
            for s in silk
        ],
        "silk_pad_overlap_unique_poly_pad_pairs": len(ovset),
        "silk_pad_overlap_segment_pad_pairs": len(overlaps),
        "silk_pad_overlap_by_silk_owner": dict(collections.Counter(k[0] for k in ovset)),
        "silk_pad_overlap_by_pad_owner": dict(collections.Counter(k[2] for k in ovset)),
        "silk_pad_overlaps": [
            {"silkRef": k[0], "silkPrim": k[1], "padRef": k[2], "padPin": k[3], "net": k[4], "worstClearanceMm": round(min(v), 4)}
            for k, v in sorted(ovset.items())
        ],
        "pad_owner_min_clearance_with_any_silk_mm": {
            ref: round(min(clr for (a, b), (clr, *_) in pair.items() if b == ref), 4)
            for ref in sorted({p["ref"] for p in pads})
        },
        "min_pair_clearances_mm": [
            {"silkRef": a, "padRef": b, "clearanceMm": round(clr, 4), "silkPrim": idn, "padPin": pn, "net": net}
            for (a, b), (clr, idn, pn, net) in sorted(pair.items(), key=lambda kv: kv[1][0])
        ],
        "silk_silk_overlap_segment_pairs": len(ssover),
        "silk_silk_segment_pairs_under_0_30mm": len(ss),
        "silk_silk_min_clearance_mm": round(min((x[0] for x in ss), default=9.0), 4),
        "silk_silk_overlap_owner_pairs": [
            {"pair": list(k), "clearanceMm": round(v[0], 4), "a": [v[1], v[2]], "b": [v[3], v[4]]}
            for k, v in sorted(pairss.items(), key=lambda kv: kv[1][0])
        ],
        "silk_silk_pairs_under_0_30mm_count": len(pairss),
        "thresholds": {
            "source": "rules/pcb-placement-rules.yaml rules.P-05b",
            "min_clearance_mm": min_clr,
            "green_clearance_mm": green_clr,
            "status": trial_name,
            "rule_basis": "cross-component silk ink vs other component copper pad AABB; cross-component silk ink vs other silk ink; own library footprint silk is informational only",
        },
        "cross_component_silk_pad": {
            "unique_poly_pad_pairs": len(pad_cross_list),
            "bucket_counts": dict(collections.Counter(x["bucket"] for x in pad_cross_list)),
            "error_below_min_count": sum(1 for x in pad_cross_list if x["clearanceMm"] < min_clr - 1e-6),
            "overlap_count": sum(1 for x in pad_cross_list if x["clearanceMm"] < -1e-6),
            "pairs_below_green": [x for x in pad_cross_list if x["clearanceMm"] < green_clr - 1e-6],
            "pairs_at_or_above_green_omitted": sum(1 for x in pad_cross_list if x["clearanceMm"] >= green_clr - 1e-6),
        },
        "cross_component_silk_silk": {
            "owner_pair_count": len(silk_pair_list),
            "bucket_counts_by_owner_pair": dict(collections.Counter(x["bucket"] for x in silk_pair_list)),
            "error_below_min_owner_pairs": sum(1 for x in silk_pair_list if x["clearanceMm"] < min_clr - 1e-6),
            "overlap_owner_pairs": sum(1 for x in silk_pair_list if x["clearanceMm"] < -1e-6),
            "owner_pairs": silk_pair_list,
        },
        "own_footprint_library_silk_informational": self_list,
    }
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: out[k] for k in ["line_widths_mm", "silk_segment_count", "silk_pad_overlap_unique_poly_pad_pairs", "silk_pad_overlap_segment_pad_pairs", "silk_pad_overlap_by_silk_owner", "silk_pad_overlap_by_pad_owner", "silk_silk_overlap_segment_pairs", "silk_silk_segment_pairs_under_0_30mm", "silk_silk_min_clearance_mm", "silk_silk_pairs_under_0_30mm_count"]}, ensure_ascii=False, indent=2))
    print("thresholds:", out["thresholds"])
    print("cross silk->pad unique pairs:", out["cross_component_silk_pad"]["unique_poly_pad_pairs"], out["cross_component_silk_pad"]["bucket_counts"])
    print("cross silk-silk owner pairs:", out["cross_component_silk_silk"]["owner_pair_count"], out["cross_component_silk_silk"]["bucket_counts_by_owner_pair"])
    print("silk-silk overlaps by owner pair:")
    for x in out["cross_component_silk_silk"]["owner_pairs"]:
        if x["clearanceMm"] < 0:
            print(" ", x["pair"], "worst", x["clearanceMm"], "mm", x["bucket"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
