#!/usr/bin/env python3
"""Fail-closed PCB layout/silkscreen manufacturability audit for placement quality.

Complements DRC/routing-policy/release-gate. It catches user-visible quality defects that
native DRC does not: foreign silk over pads, silk text collisions, tiny/far/back-side
reference designators, missing connector pin labels, mechanical symmetry/compactness,
equal mounting-hole edge margins, GND pad local via fanout, and undeclared placement priority.

Inputs: EDA readback geometry (mm), snapshot (components/pads/strings), optional footprint
silk report from pcb-footprint-silk-audit.py, placement plan and project quality spec YAML.
This is an offline geometric audit; it does not replace DRC, 3D or vendor DFM.
"""
from __future__ import annotations
import argparse, json, math, sys
from pathlib import Path
import yaml

SCHEMA = "pcb-layout-quality-audit/v1"
DEFAULT_MIN_SILK_MM = 1.0


def load_json(path):
    v = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    return v.get("value", v) if isinstance(v, dict) and "value" in v else v


def bbox_union(boxes):
    if not boxes:
        return None
    return [min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes)]


def bbox_center(b):
    return ((b[0] + b[2]) / 2.0, (b[1] + b[3]) / 2.0)


def bbox_distance(a, b):
    dx = max(a[0] - b[2], b[0] - a[2], 0.0)
    dy = max(a[1] - b[3], b[1] - a[3], 0.0)
    return math.hypot(dx, dy)


def point_bbox_distance(p, b):
    dx = max(b[0] - p[0], p[0] - b[2], 0.0)
    dy = max(b[1] - p[1], p[1] - b[3], 0.0)
    return math.hypot(dx, dy)


def point_in_bbox(p, b, eps=1e-6):
    return b[0] - eps <= p[0] <= b[2] + eps and b[1] - eps <= p[1] <= b[3] + eps


def text_bbox(s):
    """Conservative stroke-font ink box (mm). The EDA exposes no bbox API for strings.
    Calibrated against default stroke glyphs: advance ~0.62*font, ink height ~1.05*font,
    plus half stroke each side. Center alignMode=5; rotations 0/90 supported.
    """
    text = str(s.get("text", ""))
    fs = float(s.get("fontSize", 0.0) or 0.0)
    lw = float(s.get("lineWidthMm", s.get("lineWidth", fs * 0.15)) or fs * 0.15)
    if lw > 1.0:  # raw mil line width fallback
        lw *= 0.0254
    w = max(1, len(text)) * fs * 0.62 + lw
    h = fs * 1.05 + lw
    rot = float(s.get("rotation", 0) or 0) % 180
    if abs(rot - 90) < 1e-3:
        w, h = h, w
    x, y = float(s["x"]), float(s["y"])
    align = s.get("alignMode", s.get("align", 5))
    # align 5=CENTER. For other modes use anchor as left/top conservative enough for our boards.
    if align == 5:
        return [x - w / 2, y - h / 2, x + w / 2, y + h / 2]
    return [x - lw / 2, y - h / 2, x + w, y + h / 2]


def comp_env(comp):
    boxes = [p["bbox"] for p in comp.get("pads", []) if p.get("bbox")]
    return bbox_union(boxes)


def comp_center(comp):
    b = comp_env(comp)
    if b:
        return bbox_center(b)
    return (float(comp.get("x", 0)), float(comp.get("y", 0)))


def rot_comp(c):
    return float(c.get("rotation", c.get("rot", 0)) or 0) % 360


def audit(geo, snap, plan, spec, fp_report):
    errors, warnings, infos = [], [], []

    def err(code, msg, **detail):
        errors.append({"code": code, "severity": "ERROR", "msg": msg, "detail": detail})

    def warn(code, msg, **detail):
        warnings.append({"code": code, "severity": "WARNING", "msg": msg, "detail": detail})

    comps = snap.get("components", {})
    strings = snap.get("strings", [])
    plan_board = plan.get("board", {})
    W, H = float(plan_board.get("width", 0)), float(plan_board.get("height", 0))
    silk_cfg = spec.get("silk", {})
    min_silk = float(silk_cfg.get("minFontMm", spec.get("minSilkFontMm", DEFAULT_MIN_SILK_MM)))
    ref_max = float(silk_cfg.get("refMaxDistanceMm", 3.0))
    label_max = float(silk_cfg.get("functionalLabelMaxDistanceMm", 3.0))
    layer_top, layer_bottom = 3, 4

    # 01/04: footprint silk ink vs foreign pads / foreign silk.
    if fp_report is None:
        err("LQ00_FOOTPRINT_SILK_REPORT_MISSING", "footprint silk report required (pcb-footprint-silk-audit.py)")
    else:
        th = fp_report.get("thresholds", {})
        fp_min = float(th.get("min_clearance_mm", 0.15))
        csp = fp_report.get("cross_component_silk_pad", {})
        for x in csp.get("pairs_below_green", []):
            clr = float(x.get("clearanceMm", 0.0))
            if clr < fp_min - 1e-6:
                code = "LQ01_FOREIGN_SILK_OVERLAPS_PAD" if clr < -1e-6 else "LQ01_FOREIGN_SILK_TOO_CLOSE_TO_PAD"
                err(code, f"{x.get('silkRef')} silk {x.get('silkPrim')} vs {x.get('padRef')}.{x.get('padPin')} clearance {clr:.4f}mm < {fp_min}mm",
                    silkRef=x.get("silkRef"), silkPrim=x.get("silkPrim"), padRef=x.get("padRef"), padPin=x.get("padPin"), net=x.get("net"), clearanceMm=clr, minClearanceMm=fp_min)
        css = fp_report.get("cross_component_silk_silk", {})
        for x in css.get("owner_pairs", []):
            clr = float(x.get("clearanceMm", 0.0))
            if clr < fp_min - 1e-6:
                code = "LQ04_SILK_SILK_OVERLAP" if clr < -1e-6 else "LQ04_SILK_SILK_TOO_CLOSE"
                err(code, f"foreign component silk {x.get('pair')} clearance {clr:.4f}mm < {fp_min}mm", pair=x.get("pair"), clearanceMm=clr, minClearanceMm=fp_min, a=x.get("a"), b=x.get("b"))

    # 02: board-level visible silk font height must use project default floor.
    for s in strings:
        if s.get("layer") not in (layer_top, layer_bottom):
            continue
        fs = float(s.get("fontSize", 0.0) or 0.0)
        if fs + 1e-9 < min_silk:
            role = "reference" if s.get("text") in comps else "user_facing"
            err("LQ02_SILK_FONT_BELOW_DEFAULT", f"'{s.get('text')}' font {fs:.4f}mm < default floor {min_silk}mm on layer {s.get('layer')}", text=s.get("text"), layer=s.get("layer"), fontSizeMm=fs, minMm=min_silk, role=role)

    # Board-level STRING ink boxes: programmatic extents vs exposed pads and other text on same side.
    sb=[(s,text_bbox(s)) for s in strings if s.get('layer') in (layer_top,layer_bottom)]
    for s,b in sb:
        sl=int(s['layer'])
        for ref,c in comps.items():
            for pad in c.get('pads',[]):
                pl=int(pad.get('layer',1) or 1)
                # Bottom SMD pads (layer 2) are solder-mask openings too; board
                # silk on the bottom side must not print over them just as top
                # silk must not print over layer-1 SMD pads. Through-hole pads
                # (layer 12) are exposed on both sides.
                exposed = (sl==layer_top and pl in (1,12)) or (sl==layer_bottom and pl in (2,12))
                if exposed and bbox_distance(b,pad['bbox']) <= 1e-6:
                    err('LQ04_BOARD_SILK_TEXT_OVERLAPS_PAD', f"text '{s.get('text')}' layer {sl} ink overlaps {ref}.{pad.get('n')} pad", text=s.get('text'), layer=sl, padRef=ref, padPin=str(pad.get('n')), textBboxMm=[round(x,4) for x in b], padBboxMm=pad['bbox'])
    for i in range(len(sb)):
        a,ba=sb[i]
        for j in range(i+1,len(sb)):
            b,bb=sb[j]
            if a.get('layer')!=b.get('layer'): continue
            if bbox_distance(ba,bb) <= 1e-6:
                err('LQ04_BOARD_SILK_TEXT_OVERLAP', f"text '{a.get('text')}' overlaps text '{b.get('text')}' on layer {a.get('layer')}", a=a.get('text'), b=b.get('text'), layer=a.get('layer'), aBboxMm=[round(x,4) for x in ba], bBboxMm=[round(x,4) for x in bb])

    # 03: every declared user-facing connector/interface pin needs a top label near its pad.
    for grp in spec.get("functionalLabels", []):
        ref = grp.get("ref")
        side = grp.get("side", "top")
        layer = layer_top if side == "top" else layer_bottom
        comp = comps.get(ref, {})
        pins = {str(p.get("n")): p for p in comp.get("pads", [])}
        for item in grp.get("labels", []):
            pin, expected = str(item.get("pin")), item.get("text")
            pad = pins.get(pin)
            if pad is None:
                err("LQ03_FUNCTIONAL_LABEL_PIN_MISSING", f"{ref}.{pin} pad not in snapshot for label '{expected}'", ref=ref, pin=pin, text=expected)
                continue
            candidates = [s for s in strings if s.get("layer") == layer and s.get("text") == expected]
            best = None
            for s in candidates:
                d = bbox_distance(text_bbox(s), pad["bbox"])
                if best is None or d < best[0]:
                    best = (d, s)
            if best is None:
                err("LQ03_TOP_FUNCTIONAL_LABEL_MISSING", f"{ref}.{pin} expected top label '{expected}' not found", ref=ref, pin=pin, text=expected, side=side)
            elif best[0] > label_max + 1e-6:
                err("LQ03_FUNCTIONAL_LABEL_NOT_NEAR_PIN", f"{ref}.{pin} label '{expected}' nearest matching string is {best[0]:.3f}mm from pad > {label_max}mm", ref=ref, pin=pin, text=expected, distanceMm=round(best[0], 4), maxMm=label_max, string=best[1])

    # 05: every component needs its reference on its mounting side and near its own pads.
    for ref, c in sorted(comps.items()):
        clayer = int(c.get("layer", 1) or 1)
        want_layer = layer_top if clayer == 1 else layer_bottom
        side = "top" if want_layer == layer_top else "bottom"
        env = comp_env(c)
        cands = [s for s in strings if s.get("text") == ref]
        same = [s for s in cands if s.get("layer") == want_layer]
        _back_allowed_for_ref = set(((((spec.get('silk') or {}).get('classification') or {}).get('reference') or {}).get('backsideAllowedRefs') or []))
        if not same:
            if cands and ref in _back_allowed_for_ref:
                continue  # explicitly allowed backside compensation; LQ15 validates projected position
            if cands:
                err("LQ05_REFERENCE_WRONG_SIDE", f"{ref} reference is only on layers {sorted(set(s.get('layer') for s in cands))}; component is mounted {side} (needs layer {want_layer})", ref=ref, componentSide=side, foundLayers=sorted(set(s.get("layer") for s in cands)))
            else:
                err("LQ05_REFERENCE_MISSING", f"{ref} has no visible board-level reference string", ref=ref, componentSide=side)
            continue
        best = min(((bbox_distance(text_bbox(s), env) if env else math.hypot(float(s['x'])-comp_center(c)[0], float(s['y'])-comp_center(c)[1]), s) for s in same), key=lambda t: t[0])
        if best[0] > ref_max + 1e-6:
            err("LQ05_REFERENCE_TOO_FAR", f"{ref} nearest {side} reference is {best[0]:.3f}mm from its component pads > {ref_max}mm", ref=ref, distanceMm=round(best[0], 4), maxMm=ref_max, string=best[1])

    # 06: declared symmetry groups relative to board center line.
    for g in spec.get("symmetryGroups", []):
        axis = g.get("axis", "y")
        target = (W / 2.0) if axis == "x" else (H / 2.0)
        tol = float(g.get("toleranceMm", 0.1))
        for ref in g.get("refs", []):
            if ref not in comps:
                err("LQ06_SYMMETRY_COMPONENT_MISSING", f"{g.get('id')}: component {ref} missing", group=g.get("id"), ref=ref)
                continue
            cx, cy = comp_center(comps[ref])
            val = cx if axis == "x" else cy
            if abs(val - target) > tol + 1e-9:
                err("LQ06_SYMMETRY_DEVIATION", f"{ref} {axis}-center {val:.3f}mm differs from board center {target:.3f}mm by {val-target:+.3f}mm > {tol}mm", group=g.get("id"), ref=ref, axis=axis, valueMm=round(val, 4), boardCenterMm=round(target, 4), deviationMm=round(val - target, 4), toleranceMm=tol)

    # 07: compactness target envelope.
    bt = spec.get("boardTarget", {})
    if bt:
        tw, th, tol = float(bt["widthMm"]), float(bt["heightMm"]), float(bt.get("toleranceMm", 0.05))
        if abs(W - tw) > tol + 1e-9:
            err("LQ07_BOARD_WIDTH_NOT_TARGET", f"board width {W:.3f}mm != target {tw}mm ±{tol}mm", actualMm=W, targetMm=tw, deltaMm=round(W - tw, 4), toleranceMm=tol)
        if abs(H - th) > tol + 1e-9:
            err("LQ07_BOARD_HEIGHT_NOT_TARGET", f"board height {H:.3f}mm != target {th}mm ±{tol}mm", actualMm=H, targetMm=th, deltaMm=round(H - th, 4), toleranceMm=tol)
        if W * H > tw * th + 0.01:
            err("LQ07_BOARD_AREA_EXCEEDS_TARGET", f"board area {W*H:.2f}mm2 exceeds target {tw*th:.2f}mm2", areaMm2=round(W*H, 2), targetAreaMm2=round(tw*th, 2))

    # 08: declared alignment groups, measured on copper pad envelope centers.
    for g in spec.get("alignmentGroups", []):
        axis = g.get("axis", "x"); idx = 0 if axis == "x" else 1
        tol = float(g.get("toleranceMm", 0.05))
        vals = {}
        for ref in g.get("refs", []):
            if ref not in comps:
                err("LQ08_ALIGNMENT_COMPONENT_MISSING", f"{g.get('id')}: component {ref} missing", group=g.get("id"), ref=ref)
            else:
                vals[ref] = comp_center(comps[ref])[idx]
        if vals:
            lo, hi = min(vals.values()), max(vals.values())
            if hi - lo > tol + 1e-9:
                err("LQ08_ALIGNMENT_GROUP_MISALIGNED", f"{g.get('id')} {axis}-centers spread {hi-lo:.3f}mm > {tol}mm: " + ", ".join(f"{r}={v:.3f}" for r, v in vals.items()), group=g.get("id"), axis=axis, centersMm={k: round(v, 4) for k, v in vals.items()}, spreadMm=round(hi - lo, 4), toleranceMm=tol)

    # 09: each SMD GND pad should reach its own nearby via without passing through another SMD pad.
    gp = spec.get("gndViaPolicy", {})
    if gp and gp.get("enabled", True):
        net = gp.get("net", "GND")
        maxd = float(gp.get("maxDirectViaDistanceMm", 2.5))
        vias = [v for v in geo.get("vias", []) if v.get("net") == net]
        lines = [l for l in geo.get("lines", []) if l.get("net") == net]
        smd = []
        for ref, c in comps.items():
            for p in c.get("pads", []):
                if p.get("net") == net and p.get("layer") != 12 and p.get("hole") is None:
                    smd.append((ref, str(p.get("n")), p))
        # endpoint adjacency (tracks have same net/layer)
        for ref, pin, p in smd:
            pb = p["bbox"]; pcx, pcy = p.get("x", (pb[0]+pb[2])/2), p.get("y", (pb[1]+pb[3])/2)
            direct = None
            # via inside pad copper counts as direct (via_in_pad policy separately flags process risk)
            for v in vias:
                if point_in_bbox((v["x"], v["y"]), pb):
                    direct = ("via_in_pad", v, 0.0); break
            if direct is None:
                cand = [v for v in vias if math.hypot(v["x"] - pcx, v["y"] - pcy) <= maxd + 1e-6]
                # Build adjacency among tracks on pad's layer. A path may not terminate/pass through another SMD GND pad.
                pl = int(p.get("layer", 1))
                layer_lines = [l for l in lines if int(l.get("layer", 1)) == pl]
                def touches_pad(l, box, eps=0.06):
                    for q in ((l["x1"], l["y1"]), (l["x2"], l["y2"])):
                        if point_in_bbox(q, box, eps): return True
                    # center segment intersects bbox (axis-aligned or diagonal): sample endpoints + dense
                    for k in range(1, 20):
                        t = k / 20.0
                        if point_in_bbox((l["x1"] + (l["x2"] - l["x1"]) * t, l["y1"] + (l["y2"] - l["y1"]) * t), box, 0.0): return True
                    return False
                start = [i for i, l in enumerate(layer_lines) if touches_pad(l, pb)]
                seen = set(); stack = list(start); via_hit = None
                other_boxes = [q["bbox"] for rr, nn, q in smd if not (rr == ref and nn == pin)]
                def touch_via(l, v):
                    r = float(v.get("dia", 0.6)) / 2 + float(l.get("w", 0.2)) / 2
                    for q in ((l["x1"], l["y1"]), (l["x2"], l["y2"])):
                        if math.hypot(q[0] - v["x"], q[1] - v["y"]) <= r + 1e-6: return True
                    # distance center->segment <= r
                    dx, dy = l["x2"] - l["x1"], l["y2"] - l["y1"]; L = dx * dx + dy * dy
                    if L > 1e-12:
                        t = max(0, min(1, ((v["x"] - l["x1"]) * dx + (v["y"] - l["y1"]) * dy) / L))
                        if math.hypot(l["x1"] + t * dx - v["x"], l["y1"] + t * dy - v["y"]) <= r + 1e-6: return True
                    return False
                while stack and via_hit is None:
                    i = stack.pop()
                    if i in seen: continue
                    seen.add(i); l = layer_lines[i]
                    for v in cand:
                        if touch_via(l, v): via_hit = v; break
                    if via_hit: break
                    # Do not traverse through another SMD GND pad: tracks touching it only allowed if it's the start pad.
                    if any(touches_pad(l, ob, 0.01) for ob in other_boxes):
                        continue
                    # adjacency by shared endpoint on same layer
                    ends = ((l["x1"], l["y1"]), (l["x2"], l["y2"]))
                    for j, l2 in enumerate(layer_lines):
                        if j in seen or j == i: continue
                        if any(math.hypot(a[0]-b[0], a[1]-b[1]) <= 0.035 for a in ends for b in ((l2["x1"], l2["y1"]), (l2["x2"], l2["y2"]))):
                            stack.append(j)
                if via_hit:
                    direct = ("track_to_via", via_hit, math.hypot(via_hit["x"] - pcx, via_hit["y"] - pcy))
            if direct is None:
                err("LQ09_GND_PAD_NO_DIRECT_VIA", f"{ref}.{pin} SMD GND pad has no directly reachable nearby GND via <= {maxd}mm without routing through another SMD pad", ref=ref, pin=pin, net=net, padCenterMm=[round(pcx, 4), round(pcy, 4)], maxDirectViaDistanceMm=maxd)
            else:
                infos.append({"code": "LQ09_GND_PAD_DIRECT_VIA_OK", "ref": ref, "pin": pin, "kind": direct[0], "viaMm": [direct[1]["x"], direct[1]["y"]], "distanceMm": round(direct[2], 4)})

    # 10: mounting hole corner margins equal to adjacent edges.
    for h in plan.get("holes", []):
        x, y = float(h["x"]), float(h["y"])
        dx, dy = min(x, W - x), min(y, H - y)
        tol = float(spec.get("mechanical", {}).get("holeEdgeDistanceToleranceMm", 0.05))
        if abs(dx - dy) > tol + 1e-9:
            err("LQ10_MOUNTING_HOLE_EDGE_DISTANCE_UNEQUAL", f"{h.get('id', 'hole')} at ({x},{y}): distance to nearest vertical edge {dx:.3f}mm != nearest horizontal edge {dy:.3f}mm (tol {tol})", hole=h.get("id"), x=x, y=y, distanceToVerticalEdgeMm=round(dx, 4), distanceToHorizontalEdgeMm=round(dy, 4), toleranceMm=tol)

    # 11: equivalent same-pin-count headers should share a center axis.
    for g in spec.get("headerAlignmentGroups", []):
        axis = g.get("axis", "x"); idx = 0 if axis == "x" else 1
        tol = float(g.get("toleranceMm", 0.05)); refs = g.get("refs", [])
        counts = {r: len(comps.get(r, {}).get("pads", [])) for r in refs}
        if len(set(counts.values())) != 1 or 0 in counts.values():
            err("LQ11_HEADER_GROUP_NOT_EQUIVALENT", f"{g.get('id')}: refs do not have the same nonzero pin count: {counts}", group=g.get("id"), pinCounts=counts)
        vals = {r: comp_center(comps[r])[idx] for r in refs if r in comps}
        for r in refs:
            if r not in comps: err("LQ11_HEADER_COMPONENT_MISSING", f"{g.get('id')}: {r} missing", group=g.get("id"), ref=r)
        if vals:
            lo, hi = min(vals.values()), max(vals.values())
            if hi - lo > tol + 1e-9:
                err("LQ11_EQUIVALENT_HEADERS_MISALIGNED", f"{g.get('id')}: same-pin-count header {axis}-centers differ by {hi-lo:.3f}mm > {tol}: " + ", ".join(f"{r}={v:.3f}" for r, v in vals.items()), group=g.get("id"), axis=axis, centersMm={k: round(v, 4) for k, v in vals.items()}, spreadMm=round(hi - lo, 4), toleranceMm=tol, pinCounts=counts)

    # 12: placement order and priority must be explicit and monotonically ordered.
    po = spec.get("placementOrder", {})
    if po:
        classes = list(po.get("classes", [])); pcs = plan.get("components", [])
        if not pcs:
            err("LQ12_PLACEMENT_PLAN_EMPTY", "placement plan has no components list")
        seen_orders = {}; rows = []
        for pc in pcs:
            ref = pc.get("ref")
            order = pc.get("placementOrder", pc.get("placementRank"))
            cls = pc.get("priorityClass")
            if not isinstance(order, int) or isinstance(order, bool) or order <= 0 or cls not in classes:
                err("LQ12_PLACEMENT_PRIORITY_MISSING", f"{ref}: placementOrder(positive int) and priorityClass(in {classes}) must be declared in placement plan", ref=ref, placementOrder=order, priorityClass=cls)
                continue
            if order in seen_orders:
                err("LQ12_PLACEMENT_ORDER_DUPLICATE", f"{ref}: placementOrder {order} already used by {seen_orders[order]}", ref=ref, other=seen_orders[order], placementOrder=order)
            seen_orders[order] = ref; rows.append((order, ref, cls))
        if len(rows) == len(pcs) and rows:
            rows.sort(); nums = [r[0] for r in rows]
            if nums != list(range(1, len(rows) + 1)):
                err("LQ12_PLACEMENT_ORDER_NOT_CONTIGUOUS", f"placementOrder must be contiguous 1..N, got {nums}", orders=nums)
            prev = -1; prev_row = None
            for order, ref, cls in rows:
                ci = classes.index(cls)
                if ci < prev:
                    err("LQ12_PRIORITY_ORDER_INVERSION", f"{ref}({cls}) at order {order} is placed after lower-priority class {prev_row[1]}({prev_row[2]})", ref=ref, priorityClass=cls, order=order, previousRef=prev_row[1], previousPriorityClass=prev_row[2])
                prev = max(prev, ci); prev_row = (order, ref, cls)
        plan_refs = {pc.get("ref") for pc in pcs}; snap_refs = set(comps)
        for r in sorted(snap_refs - plan_refs): err("LQ12_PLACEMENT_PLAN_MISSING_COMPONENT", f"{r} exists in PCB snapshot but not placement plan", ref=r)
        for r in sorted(plan_refs - snap_refs): err("LQ12_PLACEMENT_PLAN_EXTRA_COMPONENT", f"{r} exists in placement plan but not PCB snapshot", ref=r)

    # 13: placement and silkscreen must be designed together, not silk added after routing.
    wf = spec.get('workflow', {}) or {}
    if wf.get('silkCoDesignRequired'):
        plan_wf = plan.get('workflow', {}) or {}
        sc = plan_wf.get('silkCoDesign') or plan.get('silkCoDesign') or {}
        stage = sc.get('stage') if isinstance(sc, dict) else None
        silk_plan = sc.get('plan') if isinstance(sc, dict) else None
        if stage not in ('placement', 'placement_stage', 'co_design') or not silk_plan:
            err('LQ13_SILK_PLACEMENT_NOT_CODESIGNED', 'project requires silkscreen and component placement in the same stage; placement plan must declare workflow.silkCoDesign.stage=placement|placement_stage|co_design and a non-empty silk plan reference', stage=stage, silkPlan=silk_plan)

    # 14: routing order and priority class must be explicit and monotonically ordered.
    rp = spec.get('routingPriority', {}) or {}
    if rp.get('required'):
        order = plan.get('routingOrder') or (plan.get('workflow', {}) or {}).get('routingOrder')
        class_of = plan.get('routingPriorityClass') or (plan.get('workflow', {}) or {}).get('routingPriorityClass')
        allowed_classes = list(rp.get('classes', []))
        if not isinstance(order, list) or not order or not isinstance(class_of, dict) or not class_of:
            err('LQ14_ROUTING_PRIORITY_MISSING', 'project requires routing priority order; placement plan must declare routingOrder (list) and routingPriorityClass mapping', hasOrder=isinstance(order, list), hasClasses=bool(class_of))
        else:
            idx = {}
            for i, n in enumerate(order):
                if n in idx:
                    err('LQ14_ROUTING_ORDER_DUPLICATE', f'net {n} appears more than once in routingOrder', net=n, orderIndex=i, firstIndex=idx[n])
                else:
                    idx[n] = i
            critical = set(rp.get('criticalNets', []))
            missing = [n for n in critical if n not in idx]
            if missing:
                err('LQ14_ROUTING_PRIORITY_MISSING_CRITICAL_NETS', f'critical nets missing from routingOrder: {missing}', missingCriticalNets=missing)
            noncritical = [i for n, i in idx.items() if n not in critical]
            if critical and noncritical:
                first_noncritical = min(noncritical)
                late = [n for n in critical if idx.get(n, 10**9) > first_noncritical]
                if late:
                    err('LQ14_ROUTING_PRIORITY_INVERSION', f'critical nets routed after noncritical nets: {late}', criticalLate=late, firstNoncriticalIndex=first_noncritical)
            if allowed_classes:
                prev = -1; prev_row = None
                for n in order:
                    cls = class_of.get(n)
                    if cls not in allowed_classes:
                        err('LQ14_ROUTING_PRIORITY_CLASS_INVALID', f'{n}: routingPriorityClass missing or not in {allowed_classes}', net=n, priorityClass=cls)
                        continue
                    ci = allowed_classes.index(cls)
                    if ci < prev:
                        err('LQ14_ROUTING_PRIORITY_INVERSION', f'{n}({cls}) at routingOrder {idx[n]} is routed after higher-priority class {prev_row[0]}({prev_row[1]})', net=n, priorityClass=cls, orderIndex=idx[n], previousNet=prev_row[0], previousPriorityClass=prev_row[1])
                    else:
                        prev = ci; prev_row = (n, cls)

    # 15+: silk classification / alignment / footprint-silk clearance / user-silk requirements.
    sc = silk_cfg.get("classification") or {}
    if sc:
        ref_cfg = sc.get("reference") or {}
        user_cfg = sc.get("user") or {}
        al_tol = float(silk_cfg.get("alignmentTolMm", 0.12))
        max_fs = silk_cfg.get("maxFontMm")
        if max_fs is not None:
            for s0 in strings:
                if s0.get("layer") in (layer_top, layer_bottom) and float(s0.get("fontSize", 0) or 0) > float(max_fs) + 1e-6:
                    err("LQ15_SILK_FONT_ABOVE_MAX", f"'{s0.get('text')}' font {s0.get('fontSize')}mm > project max {max_fs}mm", text=s0.get("text"), fontSizeMm=s0.get("fontSize"), maxMm=float(max_fs))
        # board silk text ink must not overlap any component footprint silk stroke.
        fsegs = (fp_report or {}).get("silkSegments") or []
        def _seg_bbox_hit(ax, ay, bx, by, wdt, box):
            sb = [min(ax, bx) - wdt / 2.0, min(ay, by) - wdt / 2.0, max(ax, bx) + wdt / 2.0, max(ay, by) + wdt / 2.0]
            if bbox_distance(box, sb) > 1e-9: return False
            n = max(1, int(math.hypot(bx - ax, by - ay) / 0.05))
            for k in range(n + 1):
                t = k / n
                if point_bbox_distance((ax + (bx - ax) * t, ay + (by - ay) * t), box) <= wdt / 2.0 + 1e-6: return True
            return False
        for s0 in strings:
            if s0.get("layer") not in (layer_top, layer_bottom): continue
            b = text_bbox(s0)
            for seg in fsegs:
                # Footprint strokes carry their actual side; only ink on the
                # same side can collide with the board-level string.
                if seg.get("layer", layer_top) != s0.get("layer"):
                    continue
                a, c2 = seg.get("a") or [0, 0], seg.get("b") or [0, 0]
                if _seg_bbox_hit(float(a[0]), float(a[1]), float(c2[0]), float(c2[1]), float(seg.get("w", 0.2) or 0.2), b):
                    err("LQ15_SILK_TEXT_OVERLAPS_FOOTPRINT_SILK", f"board silk '{s0.get('text')}' ink overlaps footprint silk stroke of {seg.get('ref')}", text=s0.get("text"), ref=seg.get("ref"), prim=seg.get("prim"))
                    break
        # reference-designator class: one visible same-side reference per component, centered/aligned to its component.
        if ref_cfg:
            rtol = float(ref_cfg.get("alignmentTolMm", al_tol))
            want_deg = float(ref_cfg.get("directionDeg", 0) or 0) % 360
            want_fs = ref_cfg.get("fontSizeMm")
            back_allowed = set(ref_cfg.get("backsideAllowedRefs") or [])
            for ref, c in sorted(comps.items()):
                clayer = int(c.get("layer", 1) or 1)
                want_layer = layer_top if clayer == 1 else layer_bottom
                same = [s0 for s0 in strings if s0.get("text") == ref and s0.get("layer") == want_layer]
                if not same: continue  # LQ05 covers missing/wrong side (unless explicitly backside-allowed)
                s0 = min(same, key=lambda z: bbox_distance(text_bbox(z), comp_env(c)))
                bc = bbox_center(text_bbox(s0)); cc = comp_center(c)
                dx = abs(bc[0] - cc[0]); dy = abs(bc[1] - cc[1])
                if min(dx, dy) > rtol + 1e-9:
                    err("LQ15_REFERENCE_SILK_NOT_ALIGNED_OR_CENTERED", f"{ref} reference bbox center ({bc[0]:.2f},{bc[1]:.2f}) is not on the component center x/y lines (dx={dx:.3f}, dy={dy:.3f}, tol={rtol})", ref=ref, dxMm=round(dx, 4), dyMm=round(dy, 4), toleranceMm=rtol)
                rot = float(s0.get("rotation", 0) or 0) % 360
                if abs(((rot - want_deg + 180) % 360) - 180) > 0.5:
                    err("LQ15_REFERENCE_SILK_DIRECTION_INCONSISTENT", f"{ref} reference rotation {rot} differs from reference-class direction {want_deg}", ref=ref, rotationDeg=rot, expectedDeg=want_deg)
                if want_fs is not None and abs(float(s0.get("fontSize", 0) or 0) - float(want_fs)) > 0.051:
                    err("LQ15_REFERENCE_SILK_FONT_SIZE_MISMATCH", f"{ref} reference font {s0.get('fontSize')}mm != reference-class {want_fs}mm", ref=ref, fontSizeMm=s0.get("fontSize"), expectedMm=float(want_fs))
            # explicit backside compensation (only if allowed by spec) must still be projected at the component.
            for ref in sorted(back_allowed):
                c = comps.get(ref)
                if not c: continue
                clayer = int(c.get("layer", 1) or 1)
                want_layer = layer_top if clayer == 1 else layer_bottom
                same = [s0 for s0 in strings if s0.get("text") == ref and s0.get("layer") == want_layer]
                if same: continue
                other = [s0 for s0 in strings if s0.get("text") == ref and s0.get("layer") != want_layer]
                if not other: continue  # missing handled by LQ05
                s0 = min(other, key=lambda z: bbox_distance(text_bbox(z), comp_env(c)))
                bc = bbox_center(text_bbox(s0)); cc = comp_center(c)
                dx = abs(bc[0] - cc[0]); dy = abs(bc[1] - cc[1]); dy_mir = abs((H - bc[1]) - cc[1])
                if dx > rtol + 1e-9 or (dy > rtol + 1e-9 and dy_mir > rtol + 1e-9):
                    err("LQ15_REFERENCE_BACKSIDE_NOT_AT_COMPONENT", f"{ref} backside reference is not at the corresponding component position (dx={dx:.3f}, dy={dy:.3f})", ref=ref, dxMm=round(dx, 4), dyMm=round(dy, 4), toleranceMm=rtol)
        # user-facing silk: every listed string present on its use side,
        # same direction per class/side, class font size, aligned/centered to
        # target pad/component.  A class may override side / directionDeg /
        # fontSizeMm, and one entry may override those again.  This supports a
        # bottom-mounted user-facing group (e.g. backside test-point labels)
        # without weakening the uniform-style rule for the top-side groups.
        if user_cfg:
            utol = float(user_cfg.get("alignmentTolMm", al_tol))
            classes = user_cfg.get("classes") or {}
            entries = user_cfg.get("entries") or []
            for it in entries:
                ref = it.get("ref"); text = it.get("text"); cls = it.get("cls"); pin = it.get("pin")
                cls_cfg = classes.get(cls) or {}
                use_side = it.get("side", cls_cfg.get("side", user_cfg.get("side", "top")))
                use_layer = layer_top if use_side == "top" else layer_bottom
                dir_deg = float(it.get("directionDeg", cls_cfg.get("directionDeg", user_cfg.get("directionDeg", 0))) or 0) % 360
                c = comps.get(ref, {})
                target = None
                if pin is not None:
                    for p in c.get("pads", []):
                        if str(p.get("n")) == str(pin): target = p.get("bbox"); break
                if target is None: target = comp_env(c)
                allc = [s0 for s0 in strings if s0.get("text") == text]
                samec = [s0 for s0 in allc if s0.get("layer") == use_layer]
                if not samec:
                    code = "LQ15_USER_SILK_WRONG_SIDE" if allc else "LQ15_USER_SILK_MISSING"
                    err(code, f"user silk {ref}" + (f".{pin}" if pin is not None else "") + f" '{text}' is missing on {use_side} use side", ref=ref, pin=pin, text=text)
                    continue
                s0 = min(samec, key=lambda z: bbox_distance(text_bbox(z), target)) if target else samec[0]
                if target:
                    bd = bbox_distance(text_bbox(s0), target)
                    if bd > label_max + 1e-6:
                        err("LQ15_USER_SILK_NOT_NEAR_TARGET", f"user silk {ref} '{text}' is {bd:.3f}mm from its target > {label_max}mm", ref=ref, pin=pin, text=text, distanceMm=round(bd, 4))
                    tc = bbox_center(target); bc = bbox_center(text_bbox(s0))
                    dx = abs(bc[0] - tc[0]); dy = abs(bc[1] - tc[1])
                    if min(dx, dy) > utol + 1e-9:
                        err("LQ15_USER_SILK_NOT_ALIGNED_OR_CENTERED", f"user silk {ref} '{text}' is not aligned/centered on its {'pad' if pin is not None else 'component'} center x or y axis (dx={dx:.3f}, dy={dy:.3f}, tol={utol})", ref=ref, pin=pin, text=text, dxMm=round(dx, 4), dyMm=round(dy, 4), toleranceMm=utol)
                rot = float(s0.get("rotation", 0) or 0) % 360
                if abs(((rot - dir_deg + 180) % 360) - 180) > 0.5:
                    err("LQ15_USER_SILK_DIRECTION_INCONSISTENT", f"user silk {ref} '{text}' rotation {rot} differs from uniform user-silk direction {dir_deg}", ref=ref, text=text, rotationDeg=rot, expectedDeg=dir_deg)
                exp_fs = it.get("fontSizeMm", cls_cfg.get("fontSizeMm"))
                if exp_fs is not None and abs(float(s0.get("fontSize", 0) or 0) - float(exp_fs)) > 0.051:
                    err("LQ15_USER_SILK_FONT_SIZE_MISMATCH", f"user silk {ref} '{text}' font {s0.get('fontSize')}mm != class {cls} expected {exp_fs}mm", ref=ref, text=text, cls=cls, fontSizeMm=s0.get("fontSize"), expectedMm=float(exp_fs))
            # every interaction component must be listed and covered by at least one user-facing silk entry.
            listed = set(silk_cfg.get("interactionComponents") or [])
            for ref in silk_cfg.get("interactionComponents") or []:
                if ref not in comps: err("LQ15_INTERACTION_COMPONENT_MISSING", f"interaction component {ref} not in snapshot", ref=ref)
                elif not any(e.get("ref") == ref for e in entries):
                    err("LQ15_INTERACTION_COMPONENT_NO_USER_SILK", f"interaction component {ref} has no required user-facing silk entry", ref=ref)
            covered = {e.get("ref") for e in entries if e.get("ref") in listed}
            for ref in sorted(covered):
                if ref not in listed: err("LQ15_USER_SILK_REF_NOT_DECLARED_INTERACTION", f"user silk entry ref {ref} is not listed in silk.interactionComponents", ref=ref)
        # every board-level string on either side must be classified as a
        # component reference or a declared user-silk entry.
        if sc:
            utexts = {e.get("text") for e in ((user_cfg.get("entries") or []) if user_cfg else [])}
            for s0 in strings:
                if s0.get("layer") not in (layer_top, layer_bottom): continue
                t = str(s0.get("text", ""))
                if t in comps or t in utexts: continue
                err("LQ15_SILK_STRING_UNCLASSIFIED", f"board silk string '{t}' is neither a component reference nor a declared user-facing silk entry", text=t)

    # 16: board-level silk must stay on the board and off exposed holes/vias.
    # 17: optional strict clearance against component pin-hull bodies.  Body
    # and via checks default to WARNING because some EDA projects deliberately
    # allow via-tented silk or centered designators inside an IC outline; set
    # silk.clearance.forbidViaOverlap / forbidComponentBodyOverlap = true to
    # promote them to hard errors.  Board-outside / NPTH overlap are always
    # hard errors, and minBoardMarginMm is opt-in via spec.
    clearance = silk_cfg.get("clearance") or {}
    forbid_via = bool(clearance.get("forbidViaOverlap", False))
    forbid_body = bool(clearance.get("forbidComponentBodyOverlap", False))
    min_board_margin = float(clearance.get("minBoardMarginMm", 0.0) or 0.0)
    vias_geo = geo.get("vias", []) or []
    npth_holes = snap.get("holes", []) or []
    for s0 in strings:
        layer = s0.get("layer")
        if layer not in (layer_top, layer_bottom):
            continue
        bb = text_bbox(s0)
        if W > 0 and H > 0:
            if bb[0] < 0 or bb[1] < 0 or bb[2] > W or bb[3] > H:
                err("LQ16_BOARD_SILK_OUTSIDE_BOARD",
                    f"board silk '{s0.get('text')}' ink bbox {[round(x,3) for x in bb]} is outside board {W}x{H}mm",
                    text=s0.get("text"), layer=layer, bboxMm=[round(x, 4) for x in bb])
            elif min_board_margin > 0:
                edge = min(bb[0], bb[1], W - bb[2], H - bb[3])
                if edge < min_board_margin - 1e-9:
                    err("LQ16_BOARD_SILK_TOO_CLOSE_TO_BOARD_EDGE",
                        f"board silk '{s0.get('text')}' edge margin {edge:.3f}mm < project min {min_board_margin}mm",
                        text=s0.get("text"), layer=layer, edgeMarginMm=round(edge, 4), minMm=min_board_margin)
        for h in npth_holes:
            hx, hy = float(h.get("x", 0)), float(h.get("y", 0))
            hr = float(h.get("diameter", 0) or h.get("size", 0)) / 2.0
            if hr <= 0:
                continue
            dx = max(bb[0] - hx, 0.0, hx - bb[2])
            dy = max(bb[1] - hy, 0.0, hy - bb[3])
            if math.hypot(dx, dy) <= hr + 1e-9:
                err("LQ16_BOARD_SILK_OVER_NPTH_HOLE",
                    f"board silk '{s0.get('text')}' ink overlaps NPTH hole {h.get('id', '')} at ({hx:.3f},{hy:.3f}) r={hr:.3f}mm",
                    text=s0.get("text"), layer=layer, hole=h.get("id"), holeMm=[hx, hy], radiusMm=hr)
        for v in vias_geo:
            vx, vy = float(v.get("x", 0)), float(v.get("y", 0))
            vr = float(v.get("dia", v.get("diameter", 0.6)) or 0.6) / 2.0
            dx = max(bb[0] - vx, 0.0, vx - bb[2])
            dy = max(bb[1] - vy, 0.0, vy - bb[3])
            if math.hypot(dx, dy) <= vr + 1e-9:
                msg = (f"board silk '{s0.get('text')}' ink overlaps via {v.get('net', '')} at "
                       f"({vx:.3f},{vy:.3f}) dia {vr * 2:.3f}mm")
                if forbid_via:
                    err("LQ16_BOARD_SILK_OVER_VIA", msg, text=s0.get("text"), layer=layer,
                        net=v.get("net"), viaMm=[vx, vy], diaMm=round(vr * 2, 4))
                else:
                    warn("LQ16_BOARD_SILK_OVER_VIA", msg + " (advisory; tenting/strict policy OPEN)",
                         text=s0.get("text"), layer=layer, net=v.get("net"), viaMm=[vx, vy], diaMm=round(vr * 2, 4))
    for s0 in strings:
        layer = s0.get("layer")
        if layer not in (layer_top, layer_bottom):
            continue
        bb = text_bbox(s0)
        for ref, c in comps.items():
            if (layer_top if int(c.get("layer", 1) or 1) == 1 else layer_bottom) != layer:
                continue
            env = comp_env(c)
            if env and bbox_distance(bb, env) <= 1e-9:
                msg = (f"board silk '{s0.get('text')}' ink bbox overlaps pin-hull/body envelope of {ref} "
                       f"{[round(x, 2) for x in env]} (text bbox {[round(x, 2) for x in bb]})")
                if forbid_body:
                    err("LQ16_BOARD_SILK_INSIDE_COMPONENT_BODY", msg, text=s0.get("text"), ref=ref,
                        layer=layer, textBboxMm=[round(x, 4) for x in bb], bodyHullMm=[round(x, 4) for x in env])
                else:
                    warn("LQ16_BOARD_SILK_INSIDE_COMPONENT_BODY", msg + " (advisory; pin-hull proxy)",
                         text=s0.get("text"), ref=ref, layer=layer,
                         textBboxMm=[round(x, 4) for x in bb], bodyHullMm=[round(x, 4) for x in env])

    from collections import Counter
    codes = Counter(e["code"] for e in errors)
    warn_codes = Counter(w["code"] for w in warnings)
    result = {
        "schema": SCHEMA, "ok": not errors, "verdict": "PASS" if not errors else "FAIL",
        "counts": {"errors": len(errors), "warnings": len(warnings), "infos": len(infos),
                   "errors_by_code": dict(sorted(codes.items())), "warnings_by_code": dict(sorted(warn_codes.items()))},
        "errors": errors, "warnings": warnings, "infos": infos,
        "rules": {"minSilkFontMm": min_silk, "refMaxDistanceMm": ref_max, "functionalLabelMaxDistanceMm": label_max},
        "scope": "offline layout/silk usability gate; not a replacement for native DRC, 3D, thermal, DFM or actual 1:1 print check",
    }
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--geometry", required=True); ap.add_argument("--snapshot", required=True)
    ap.add_argument("--plan", required=True); ap.add_argument("--spec", required=True)
    ap.add_argument("--footprint-silk-report")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    geo, snap, plan = load_json(a.geometry), load_json(a.snapshot), load_json(a.plan)
    spec = yaml.safe_load(Path(a.spec).read_text(encoding="utf-8-sig"))
    fpr = load_json(a.footprint_silk_report) if a.footprint_silk_report else None
    out = audit(geo, snap, plan, spec, fpr)
    Path(a.out).write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"ok": out["ok"], "verdict": out["verdict"], "counts": out["counts"]}, ensure_ascii=False))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
