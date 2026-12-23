#!/usr/bin/env python3
"""Offline low-level routing geometry checks (legacy ESP32-C3 tight profile by default).

Input: copper geometry JSON from pcb_geom_dump_final.js {lines,arcs,vias}; optional layer plan JSON.
Checks:
  ROUTE_SHARP_LINE_CORNER: at a degree-2 copper node, line->line deflection >45 deg (only straight-through or <=45 deg chamfer allowed).
  ROUTE_LONG_NON_ORTHOGONAL: a single oblique straight segment >3.500mm (short same-net direct links only; long routes must use H/V polylines with tangent arcs or <=45 chamfer).
  ROUTE_ARC_RADIUS_OUT_OF_RANGE: tangent arc radius outside plan/rules [0.15,0.5] mm.
  ROUTE_ARC_NOT_TANGENT: arc endpoint with adjacent straight line not tangent within 8 deg.
  ROUTE_UNPLANNED_NET / ROUTE_LAYER_NOT_ALLOWED / ROUTE_VIA_LIMIT_EXCEEDED.
  ROUTE_INNER_LAYER_SINGLE_NET: inner signal layer used by exactly one net (L3-only-EN anti-pattern).
A degree>=3 node is treated as a deliberate branch/pad junction; only arcs there are tangency-checked.
The historical defaults (arc .15-.50 mm and long-diagonal >3.5 mm) came from
the tightly-spaced ESP32-C3 USB bring-up.  They are NOT universal PCB rules.
For a cross-board/project policy use pcb-routing-policy-audit.py, or override
--arc-r-min-mm / --arc-r-max-mm / --max-long-diagonal-mm for this low-level pass.

No EDA dependency; evidence/exit status is the report, not invoke ok:true.
"""
from __future__ import annotations
import argparse, collections, json, math
from pathlib import Path


def dist(a, b): return math.hypot(a[0] - b[0], a[1] - b[1])
def unit(v):
    l = math.hypot(*v)
    return (v[0] / l, v[1] / l) if l > 1e-12 else (0.0, 0.0)
def rot(v, deg):
    a = math.radians(deg); c, s = math.cos(a), math.sin(a)
    return (v[0] * c - v[1] * s, v[0] * s + v[1] * c)
def dot(a, b): return a[0] * b[0] + a[1] * b[1]
def clamp(x): return max(-1.0, min(1.0, x))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("geometry"); ap.add_argument("out"); ap.add_argument("--plan")
    ap.add_argument("--arc-r-min-mm", type=float, default=0.15, help="tight-profile absolute arc radius floor (default 0.15)")
    ap.add_argument("--arc-r-max-mm", type=float, default=0.5, help="tight-profile absolute arc radius ceiling (default 0.5); use a project bend policy for other styles")
    ap.add_argument("--max-long-diagonal-mm", type=float, default=3.5, help="max single oblique straight segment for the tight profile; raise for reviewed low-speed/power classes")
    a = ap.parse_args(); geo = json.loads(Path(a.geometry).read_text(encoding="utf-8-sig")); geo = geo.get("value", geo)
    lines, arcs, vias = geo.get("lines", []), geo.get("arcs", []), geo.get("vias", [])
    errors, warnings, infos = [], [], []
    E = lambda code, msg, detail: errors.append(dict(code=code, msg=msg, detail=detail))
    tol, rmin, rmax, short_direct_max = 0.003, a.arc_r_min_mm, a.arc_r_max_mm, a.max_long_diagonal_mm
    # Cluster endpoints within tol using neighboring integer cells; keep the first seen exact point
    # for angle measurements (never quantize coordinates before computing tangency).
    cells = {}
    def node_for(net, layer, p):
        cx, cy = round(p[0] / tol), round(p[1] / tol)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for nd in cells.get((net, layer, cx + dx, cy + dy), []):
                    if dist(nd["p"], p) <= tol + 1e-12: return nd
        nd = {"p": (float(p[0]), float(p[1])), "lines": [], "arcs": []}
        cells.setdefault((net, layer, cx, cy), []).append(nd); return nd
    norm = []
    # A via is a layer transition/branch anchor, not a line-only bend. Mark its node so the
    # line-line sharp-corner rule does not misclassify two orthogonal branches leaving one via.
    for v in vias:
        node_for(v["net"], 1, (v["x"], v["y"]))["via"] = True
        node_for(v["net"], 2, (v["x"], v["y"]))["via"] = True
    for l in lines:
        p1, p2 = (l["x1"], l["y1"]), (l["x2"], l["y2"]); k = (l["net"], l["layer"])
        if dist(p1, p2) < 1e-5: E("ROUTE_ZERO_LENGTH_LINE", "zero-length line", l); continue
        dx, dy = abs(p2[0] - p1[0]), abs(p2[1] - p1[1])
        if dx > 1e-4 and dy > 1e-4 and dist(p1, p2) > short_direct_max + 1e-6:
            E("ROUTE_LONG_NON_ORTHOGONAL", f"{l['net']} L{l['layer']} oblique straight {dist(p1,p2):.3f}mm > {short_direct_max}mm; long route must be orthogonal with tangent arcs", dict(net=l["net"], layer=l["layer"], id=l["id"], lengthMm=round(dist(p1, p2), 4), maxShortMm=short_direct_max))
        node_for(*k, p1)["lines"].append(dict(id=l["id"], other=p2)); node_for(*k, p2)["lines"].append(dict(id=l["id"], other=p1))
        norm.append(dict(kind="line", id=l["id"], net=l["net"], layer=l["layer"], w=l["w"], p1=p1, p2=p2, length=dist(p1, p2)))
    for r in arcs:
        p1, p2 = (r["x1"], r["y1"]), (r["x2"], r["y2"]); k = (r["net"], r["layer"]); theta = r["angle"]; chord = dist(p1, p2)
        if abs(theta) < 1e-6 or chord < 1e-9: E("ROUTE_ARC_DEGENERATE", "zero angle/chord arc", r); continue
        radius = chord / (2 * abs(math.sin(math.radians(abs(theta)) / 2)))
        # EDA stores arc endpoints quantized to 0.0001mm, so a nominal 0.15mm fillet reads back ~0.14986; allow that quantization.
        if radius < rmin - 0.001 or radius > rmax + 0.001: E("ROUTE_ARC_RADIUS_OUT_OF_RANGE", f"arc radius {radius:.4f}mm outside [{rmin},{rmax}] (API quantization ±0.001)", dict(r, radiusMm=radius))
        cu = unit((p2[0] - p1[0], p2[1] - p1[1]))
        # Signed EDA angle: +90 = left/CCW turn; tangent at start = R(-theta/2)*chord; outward from end = -R(+theta/2)*chord.
        out_start = rot(cu, -theta / 2); out_end = (-rot(cu, theta / 2)[0], -rot(cu, theta / 2)[1])
        node_for(*k, p1)["arcs"].append(dict(id=r["id"], outward=out_start)); node_for(*k, p2)["arcs"].append(dict(id=r["id"], outward=out_end))
        arc_len = radius * abs(math.radians(theta)); norm.append(dict(kind="arc", id=r["id"], net=r["net"], layer=r["layer"], w=r["w"], p1=p1, p2=p2, length=arc_len, radius=radius, angle=theta))
    # Node assertions.
    for (net, layer, _cx, _cy), inc in cells.items():
        for inc in inc:
            p = inc["p"]; ls, ar = inc["lines"], inc["arcs"]
            if len(ls) == 2 and not ar and not inc.get("via"):
                d = [unit((v["other"][0] - p[0], v["other"][1] - p[1])) for v in ls]
                angle = math.degrees(math.acos(clamp(dot(d[0], d[1])))); turn = 180.0 - angle
                if turn > 45.0001: E("ROUTE_SHARP_LINE_CORNER", f"{net} L{layer} at ({p[0]:.3f},{p[1]:.3f}): line-only turn {turn:.2f}° >45°", dict(net=net, layer=layer, x=p[0], y=p[1], turnDeg=round(turn, 2), ids=[v["id"] for v in ls]))
            for aa in ar:
                for v in ls:
                    dl = unit((v["other"][0] - p[0], v["other"][1] - p[1])); da = aa["outward"]
                    dev = math.degrees(math.acos(clamp(abs(dot(dl, da)))))
                    if dev > 8.0001: E("ROUTE_ARC_NOT_TANGENT", f"{net} L{layer} arc {aa['id']}↔line {v['id']} tangency error {dev:.2f}°", dict(net=net, layer=layer, x=p[0], y=p[1], arc=aa["id"], line=v["id"], deviationDeg=round(dev, 2)))
    # Plan assertions.
    plan_info = None
    if a.plan:
        plan = json.loads(Path(a.plan).read_text(encoding="utf-8-sig")); pm = {n["net"]: n for n in plan["nets"]}
        used = collections.defaultdict(set); nets = collections.defaultdict(set); via_count = collections.Counter()
        for r in norm: used[r["layer"]].add(r["net"]); nets[r["net"]].add(r["layer"])
        for v in vias: via_count[v["net"]] += 1
        for v in vias:
            if v["net"] not in pm: E("ROUTE_UNPLANNED_NET", f"via net {v['net']} not in plan", v)
            elif str(1) not in [str(x) for x in pm[v["net"]]["allowed_layers"]] and str(2) not in [str(x) for x in pm[v["net"]]["allowed_layers"]]: E("ROUTE_LAYER_NOT_ALLOWED", f"via for {v['net']} not allowed plan", v)
        for r in norm:
            q = pm.get(r["net"])
            if not q: E("ROUTE_UNPLANNED_NET", f"routed net {r['net']} not in layer plan", dict(net=r["net"], id=r["id"])); continue
            if str(r["layer"]) not in [str(x) for x in q["allowed_layers"]]: E("ROUTE_LAYER_NOT_ALLOWED", f"{r['net']} uses L{r['layer']} not allowed {q['allowed_layers']}", dict(net=r["net"], id=r["id"], layer=r["layer"]))
        for net, cnt in via_count.items():
            lim = pm.get(net, {}).get("max_vias_per_net")
            if lim is not None and cnt > lim: E("ROUTE_VIA_LIMIT_EXCEEDED", f"{net} uses {cnt} vias > plan {lim}", dict(net=net, vias=cnt, limit=lim))
        for layer, ss in used.items():
            if int(layer) in (15, 16) and len(ss) == 1: E("ROUTE_INNER_LAYER_SINGLE_NET", f"inner layer {layer} routed for only one net {sorted(ss)}", dict(layer=layer, nets=sorted(ss)))
        plan_info = dict(nets_used=dict(collections.Counter(r["net"] for r in norm)), used_by_layer={str(k): sorted(v) for k, v in used.items()}, via_count=dict(via_count))
    lengths = collections.defaultdict(float)
    for r in norm: lengths[r["net"]] += r["length"]
    out = dict(ok=not errors, rules=dict(max_line_line_turn_deg=45, arc_tangent_max_dev_deg=8, arc_radius_mm=[rmin, rmax], short_direct_straight_max_mm=short_direct_max), counts=dict(lines=len(lines), arcs=len(arcs), vias=len(vias), errors=len(errors), warnings=len(warnings)), errors=errors, warnings=warnings, infos=infos, geometry_summary=dict(length_mm_by_net={k: round(v, 4) for k, v in sorted(lengths.items())}, primitives=norm), plan=plan_info)
    Path(a.out).write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(dict(ok=out["ok"], counts=out["counts"], length_mm_by_net=out["geometry_summary"]["length_mm_by_net"], plan=plan_info), ensure_ascii=False))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
