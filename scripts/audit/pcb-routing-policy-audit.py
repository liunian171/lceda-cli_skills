#!/usr/bin/env python3
"""Policy-driven offline PCB routing audit (no EDA dependency).

The legacy ``pcb-route-geometry-audit.py`` remains useful for tight turn/arc
checks.  This tool covers the general, project-parameterised part that should
survive across boards: net-class width/layer/via limits, width-aware bend
policy, optional long diagonals, required current-carrying pours, reference
planes, ground stitching, via-in-pad process policy, assembly sides, test-point
coverage, stack-up sanity, coincident/overlapping via integrity, length-tuned
group skew (true copper length including serpentine arcs), teardrop inventory,
and the native-DRC sign-off gate.

Inputs are JSON (preferred for EDA dumps) or YAML; the policy is available in
``rules/pcb-routing-policy.yaml`` and ``schemas/pcb-routing-policy.schema.json``.
All coordinates/widths/radii in the geometry document are millimetres.

Exit status: 0 when there are no active errors, 1 otherwise.  The JSON report
is the evidence; a successful process exit is not a substitute for reading it.
"""
from __future__ import annotations

import argparse
import copy
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

EPS = 1e-6
BOTTOM_LAYERS = {2, "2", "bottom", "BOTTOM", "BOT"}
TOP_LAYERS = {1, "1", "top", "TOP", "T"}


def load_document(path: str | Path):
    p = Path(path)
    text = p.read_text(encoding="utf-8-sig")
    if p.suffix.lower() in (".yaml", ".yml"):
        try:
            import yaml  # type: ignore
        except Exception as exc:  # pragma: no cover - environment dependent
            raise RuntimeError("YAML input requires PyYAML; save the policy as JSON or install PyYAML") from exc
        return yaml.safe_load(text)
    return json.loads(text)


def deep_merge(base, override):
    out = copy.deepcopy(base) if isinstance(base, dict) else {}
    if not isinstance(override, dict):
        return copy.deepcopy(override)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = deep_merge(out[key], value)
        else:
            out[key] = copy.deepcopy(value)
    return out


def as_float(v, default=None):
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def layer_is(layer, allowed):
    return str(layer) in {str(x) for x in (allowed or [])}


def fmt(v):
    return round(float(v), 4)


class Findings:
    def __init__(self):
        self.errors, self.warnings, self.infos, self.waived = [], [], [], []
        self._seen = set()

    def add(self, severity, code, msg, **detail):
        bucket = {"ERROR": self.errors, "WARN": self.warnings, "INFO": self.infos}[severity]
        item = {"severity": severity, "code": code, "msg": msg}
        if detail:
            item["detail"] = detail
        key = (severity, code, json.dumps(detail, sort_keys=True, ensure_ascii=False, default=str))
        if key in self._seen:
            return
        self._seen.add(key)
        bucket.append(item)


def effective_rule(net, policy, findings):
    classes = policy.get("classes") or {}
    nets = policy.get("nets") or {}
    base = policy.get("defaults") or {}
    nr = nets.get(net)
    if nr is None and str(policy.get("unclassified_nets") or "ignore").lower() == "ignore":
        # "ignore" means this net is outside the policy scope; do not silently
        # apply global bend/width defaults to it just because it has copper.
        return {"_class": None}
    nr = nr or {}
    if not isinstance(nr, dict):
        nr = {}
    cls = nr.get("class")
    if cls and cls not in classes:
        findings.add("ERROR", "POLICY_CLASS_UNKNOWN", f"{net}: unknown class {cls!r}", net=net, cls=cls)
    rule = deep_merge(base, classes.get(cls, {})) if cls else copy.deepcopy(base)
    rule = deep_merge(rule, nr)
    rule["_class"] = cls
    return rule


def is_filled_pour(p):
    if "filled" in p:
        return bool(p["filled"])
    if "fillCount" in p:
        return int(p.get("fillCount") or 0) > 0
    if "fillAreaMm2" in p:
        return (as_float(p.get("fillAreaMm2"), 0) or 0) > 0
    # Simple fixtures may omit "filled"; adapters must explicitly write false
    # for an unfilled POUR record so that this check can fail closed.
    return True


def is_smd_pad(pad):
    if pad.get("smd") is False or pad.get("hole"):
        return False
    if pad.get("smd") is True:
        return True
    return pad.get("layer") in (1, 2) or str(pad.get("layer")).lower() in ("top", "bottom")


def pad_bbox(pad):
    b = pad.get("bbox")
    if isinstance(b, (list, tuple)) and len(b) == 4:
        try:
            x0, y0, x1, y1 = (float(v) for v in b)
            return (min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))
        except (TypeError, ValueError):
            return None
    x, y = as_float(pad.get("x")), as_float(pad.get("y"))
    w, h = as_float(pad.get("width")), as_float(pad.get("height"))
    if None in (x, y, w, h):
        return None
    return (x - w / 2, y - h / 2, x + w / 2, y + h / 2)


def inside(pt, bbox):
    return bbox[0] - EPS <= pt[0] <= bbox[2] + EPS and bbox[1] - EPS <= pt[1] <= bbox[3] + EPS


def arc_radius(a):
    chord = math.hypot(as_float(a.get("x2"), 0) - as_float(a.get("x1"), 0),
                       as_float(a.get("y2"), 0) - as_float(a.get("y1"), 0))
    theta = abs(math.radians(as_float(a.get("angle"), 0) or 0))
    return chord / (2 * abs(math.sin(theta / 2))) if abs(math.sin(theta / 2)) > 1e-12 else None


def apply_waivers(findings, policy):
    waivers = policy.get("waivers") or []
    active = []
    for e in findings.errors:
        match = None
        for w in waivers:
            if not isinstance(w, dict) or w.get("code") != e["code"]:
                continue
            if w.get("net") and w.get("net") != (e.get("detail") or {}).get("net"):
                continue
            if not str(w.get("reason") or "").strip():
                continue
            match = w
            break
        if match:
            item = copy.deepcopy(e)
            item["waiver"] = {"reason": match.get("reason"), "approved_by": match.get("approved_by")}
            findings.waived.append(item)
        else:
            active.append(e)
    findings.errors = active


def audit(geo, policy):
    if isinstance(geo, dict) and isinstance(geo.get("value"), dict):
        geo = geo["value"]  # accept CLI invoke envelope
    geo = geo or {}
    policy = policy or {}
    findings = Findings()
    if not isinstance(geo, dict):
        raise ValueError("geometry root must be an object")
    if not isinstance(policy, dict):
        raise ValueError("policy root must be an object")
    if policy.get("schema") and policy.get("schema") != "lceda-pcb-routing-policy-v1":
        findings.add("WARN", "POLICY_SCHEMA_VERSION_UNKNOWN", f"unexpected policy schema {policy.get('schema')!r}", schema=policy.get("schema"))

    lines = geo.get("lines") or []
    arcs = geo.get("arcs") or []
    vias = geo.get("vias") or []
    pours = geo.get("pours") or []
    pads = geo.get("pads") or []
    teardrops = geo.get("teardrops") or []
    components = geo.get("components") or []
    test_points = geo.get("testPoints") or geo.get("test_points") or []
    nets_map = policy.get("nets") or {}
    rules_cache = {}
    used_nets = set()
    by_net = defaultdict(lambda: {"lines": [], "arcs": [], "vias": []})

    for i, l in enumerate(lines):
        net = str(l.get("net") or "")
        if not net:
            continue
        used_nets.add(net)
        by_net[net]["lines"].append(l)
        rule = rules_cache.setdefault(net, effective_rule(net, policy, findings))
        lid = l.get("layer")
        if rule.get("layers") and not layer_is(lid, rule["layers"]):
            findings.add("ERROR", "ROUTE_LAYER_NOT_ALLOWED", f"{net}: line layer {lid} not in allowed layers {rule['layers']}", net=net, layer=lid, id=l.get("id"))
        w = as_float(l.get("w"))
        if w is not None:
            lo, hi = as_float(rule.get("min_track_width_mm")), as_float(rule.get("max_track_width_mm"))
            if lo is not None and w < lo - EPS:
                findings.add("ERROR", "ROUTE_TRACK_WIDTH_BELOW_MIN", f"{net}: track width {w:.4f}mm < {lo}mm", net=net, layer=lid, widthMm=fmt(w), minMm=lo, id=l.get("id"))
            if hi is not None and w > hi + EPS:
                findings.add("ERROR", "ROUTE_TRACK_WIDTH_ABOVE_MAX", f"{net}: track width {w:.4f}mm > {hi}mm", net=net, layer=lid, widthMm=fmt(w), maxMm=hi, id=l.get("id"))
        diag = rule.get("diagonal") or {}
        max_diag = as_float(diag.get("max_length_mm")) if isinstance(diag, dict) else None
        if isinstance(diag, dict) and max_diag is not None:
            x1, y1, x2, y2 = (as_float(l.get(k), 0) or 0 for k in ("x1", "y1", "x2", "y2"))
            dx, dy = abs(x2 - x1), abs(y2 - y1)
            length = math.hypot(dx, dy)
            if dx > 1e-6 and dy > 1e-6 and length > max_diag + EPS:
                findings.add("ERROR", "ROUTE_LONG_DIAGONAL", f"{net}: oblique segment {length:.3f}mm > class limit {max_diag}mm", net=net, layer=lid, lengthMm=fmt(length), maxMm=max_diag, id=l.get("id"))

    for i, a in enumerate(arcs):
        net = str(a.get("net") or "")
        if not net:
            continue
        used_nets.add(net)
        by_net[net]["arcs"].append(a)
        rule = rules_cache.setdefault(net, effective_rule(net, policy, findings))
        # Teardrops/fillets are manufacturing copper, not route bends.
        role = str(a.get("arcRole") or a.get("role") or a.get("kind") or "").lower()
        if role in ("teardrop", "tear"):
            continue
        lid = a.get("layer")
        if rule.get("layers") and not layer_is(lid, rule["layers"]):
            findings.add("ERROR", "ROUTE_LAYER_NOT_ALLOWED", f"{net}: arc layer {lid} not in allowed layers {rule['layers']}", net=net, layer=lid, id=a.get("id"))
        w = as_float(a.get("w"))
        if w is not None:
            lo, hi = as_float(rule.get("min_track_width_mm")), as_float(rule.get("max_track_width_mm"))
            if lo is not None and w < lo - EPS:
                findings.add("ERROR", "ROUTE_TRACK_WIDTH_BELOW_MIN", f"{net}: arc width {w:.4f}mm < {lo}mm", net=net, layer=lid, widthMm=fmt(w), minMm=lo, id=a.get("id"))
            if hi is not None and w > hi + EPS:
                findings.add("ERROR", "ROUTE_TRACK_WIDTH_ABOVE_MAX", f"{net}: arc width {w:.4f}mm > {hi}mm", net=net, layer=lid, widthMm=fmt(w), maxMm=hi, id=a.get("id"))
        # Serpentine/delay-tuning arcs deliberately use small radii and often
        # connect arc-to-arc; their acceptance is length/skew + clearance, not
        # the normal routing bend-radius band.
        if role in ("serpentine", "meander", "tune", "tuning"):
            continue
        bend = rule.get("bend") or {}
        if isinstance(bend, dict) and any(k in bend for k in ("radius_ratio_min", "radius_ratio_max", "abs_min_mm", "abs_max_mm")):
            r = arc_radius(a)
            if r is None:
                findings.add("WARN", "ROUTE_ARC_RADIUS_UNKNOWN", f"{net}: arc {a.get('id')} radius could not be derived", net=net, id=a.get("id"))
            else:
                rmin, rmax = as_float(bend.get("abs_min_mm")), as_float(bend.get("abs_max_mm"))
                if rmin is not None and r < rmin - 1e-3:
                    findings.add("ERROR", "ROUTE_ARC_RADIUS_ABS_OUT_OF_RANGE", f"{net}: arc radius {r:.4f}mm < {rmin}mm", net=net, layer=lid, radiusMm=fmt(r), minMm=rmin, id=a.get("id"))
                if rmax is not None and r > rmax + 1e-3:
                    findings.add("ERROR", "ROUTE_ARC_RADIUS_ABS_OUT_OF_RANGE", f"{net}: arc radius {r:.4f}mm > {rmax}mm", net=net, layer=lid, radiusMm=fmt(r), maxMm=rmax, id=a.get("id"))
                if w and w > EPS:
                    ratio = r / w
                    rlo, rhi = as_float(bend.get("radius_ratio_min")), as_float(bend.get("radius_ratio_max"))
                    if rlo is not None and ratio < rlo - 1e-3:
                        findings.add("ERROR", "ROUTE_ARC_RADIUS_RATIO_BELOW_MIN", f"{net}: arc radius/track width {ratio:.2f} < {rlo}", net=net, layer=lid, ratio=fmt(ratio), minRatio=rlo, radiusMm=fmt(r), widthMm=fmt(w), id=a.get("id"))
                    if rhi is not None and ratio > rhi + 1e-3:
                        findings.add("ERROR", "ROUTE_ARC_RADIUS_RATIO_ABOVE_MAX", f"{net}: arc radius/track width {ratio:.2f} > {rhi}", net=net, layer=lid, ratio=fmt(ratio), maxRatio=rhi, radiusMm=fmt(r), widthMm=fmt(w), id=a.get("id"))

    for v in vias:
        net = str(v.get("net") or "")
        if not net:
            continue
        used_nets.add(net)
        by_net[net]["vias"].append(v)
        rule = rules_cache.setdefault(net, effective_rule(net, policy, findings))
        limit = rule.get("max_vias")
        if isinstance(limit, (int, float)) and len(by_net[net]["vias"]) > int(limit) + EPS:
            findings.add("ERROR", "ROUTE_VIA_LIMIT_EXCEEDED", f"{net}: {len(by_net[net]['vias'])} vias > limit {int(limit)}", net=net, vias=len(by_net[net]["vias"]), limit=int(limit))

    # Via integrity: coincident duplicates and intersecting drills. Native DRC
    # should catch these too, but imported/old boards often carry stale duplicates.
    via_policy = policy.get("via_integrity") or {}
    coincident_tol = float(via_policy.get("coincident_tolerance_mm", 0.005) or 0)
    min_hole_gap = float(via_policy.get("min_hole_to_hole_mm", 0.0) or 0.0)
    via_rows = []
    for v in vias:
        x, y = as_float(v.get("x")), as_float(v.get("y"))
        if x is None or y is None:
            continue
        hole = as_float(v.get("hole", v.get("holeDiameter")))
        via_rows.append({"v": v, "x": x, "y": y, "hole": hole, "net": str(v.get("net") or ""), "id": v.get("id")})
    parent = list(range(len(via_rows)))
    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra
    for i in range(len(via_rows)):
        for j in range(i + 1, len(via_rows)):
            if math.hypot(via_rows[i]["x"] - via_rows[j]["x"], via_rows[i]["y"] - via_rows[j]["y"]) <= coincident_tol + EPS:
                union(i, j)
    via_groups = defaultdict(list)
    for i in range(len(via_rows)):
        via_groups[find(i)].append(i)
    coincident_groups = []
    for members in via_groups.values():
        if len(members) < 2:
            continue
        v0 = via_rows[members[0]]
        nets_in_group = sorted({via_rows[i]["net"] for i in members})
        item = {"x": fmt(v0["x"]), "y": fmt(v0["y"]), "count": len(members), "excess": len(members) - 1,
                "nets": nets_in_group, "ids": [via_rows[i]["id"] for i in members]}
        coincident_groups.append(item)
        if len(nets_in_group) > 1:
            findings.add("ERROR", "ROUTE_COINCIDENT_VIA_DIFFERENT_NETS", f"{len(members)} coincident vias at ({v0['x']:.3f},{v0['y']:.3f}) span different nets {nets_in_group}", **item)
        else:
            findings.add("ERROR", "ROUTE_COINCIDENT_VIA_GROUP", f"{len(members)} coincident vias for net {nets_in_group[0]} at ({v0['x']:.3f},{v0['y']:.3f}); keep one", **item)
    overlapping_holes = []
    for i in range(len(via_rows)):
        for j in range(i + 1, len(via_rows)):
            a, b = via_rows[i], via_rows[j]
            if find(i) == find(j):
                continue  # already reported as coincident group
            if a["hole"] is None or b["hole"] is None:
                continue
            dist = math.hypot(a["x"] - b["x"], a["y"] - b["y"])
            gap = dist - (a["hole"] / 2 + b["hole"] / 2)
            if gap < min_hole_gap - EPS:
                item = {"vias": [a["id"], b["id"]], "nets": [a["net"], b["net"]], "centerDistanceMm": fmt(dist),
                        "holeGapMm": fmt(gap), "minGapMm": min_hole_gap}
                overlapping_holes.append(item)
                findings.add("ERROR", "ROUTE_VIA_HOLE_OVERLAP", f"via drills {a['id']} and {b['id']} overlap or violate hole gap {min_hole_gap}mm (gap {gap:.4f}mm)", **item)

    unclassified = str(policy.get("unclassified_nets") or "ignore").lower()
    if unclassified in ("warn", "error"):
        for net in sorted(used_nets):
            if net not in nets_map:
                findings.add("WARN" if unclassified == "warn" else "ERROR", "ROUTE_NET_UNCLASSIFIED", f"{net}: routed net has no project policy entry", net=net)

    # Required current-carrying pours.
    for net in sorted(used_nets | set(nets_map)):
        if net not in rules_cache:
            continue
        rule = rules_cache[net]
        pour = rule.get("pour") or {}
        if not isinstance(pour, dict) or not pour.get("required"):
            continue
        ps = [p for p in pours if str(p.get("net") or "") == net]
        filled = [p for p in ps if is_filled_pour(p)]
        if not filled:
            code = "ROUTE_POUR_NOT_FILLED" if ps else "ROUTE_POUR_REQUIRED_MISSING"
            findings.add("ERROR", code, f"{net}: class requires a filled current-carrying pour ({len(ps)} pour object(s), 0 filled)", net=net, pourObjects=len(ps))
            continue
        for layer in pour.get("layers") or []:
            if not any(layer_is(p.get("layer"), [layer]) for p in filled):
                findings.add("ERROR", "ROUTE_POUR_REQUIRED_LAYER_MISSING", f"{net}: no filled pour on required layer {layer}", net=net, layer=layer)
        min_count = int(pour.get("min_count") or 1)
        if len(filled) < min_count:
            findings.add("ERROR", "ROUTE_POUR_REQUIRED_MISSING", f"{net}: {len(filled)} filled pours < required {min_count}", net=net, filled=len(filled), minCount=min_count)

    # Reference-plane existence (the auditor proves presence/fill, not current continuity).
    stack = policy.get("stackup") or {}
    plane_reqs = list(stack.get("required_planes") or [])
    for net, rule in rules_cache.items():
        ref = rule.get("reference") or {}
        if isinstance(ref, dict) and ref.get("required"):
            entry = {"layer": ref.get("layer"), "net": ref.get("net"), "kind": ref.get("kind")}
            if entry not in plane_reqs:
                plane_reqs.append(entry)
    for req in plane_reqs:
        layer, rnet = req.get("layer"), req.get("net")
        candidates = [p for p in pours if layer_is(p.get("layer"), [layer]) and is_filled_pour(p)]
        if rnet:
            candidates = [p for p in candidates if str(p.get("net") or "") == str(rnet)]
        if not candidates:
            findings.add("ERROR", "ROUTE_REFERENCE_PLANE_MISSING", f"required plane missing/unfilled: layer={layer}, net={rnet or '*'}", layer=layer, net=rnet)

    ground = policy.get("ground") or {}
    if isinstance(ground, dict) and ground.get("min_vias") is not None:
        gnet = ground.get("net", "GND")
        count = sum(1 for v in vias if str(v.get("net") or "") == gnet)
        need = int(ground.get("min_vias") or 0)
        if count < need:
            findings.add("ERROR", "ROUTE_GROUND_STITCHING_BELOW_MIN", f"{gnet}: {count} vias < required {need}", net=gnet, vias=count, minVias=need)

    # Via-in-pad process policy.
    vip = policy.get("via_in_pad") or {}
    mode = str(vip.get("default") or "warn").lower()
    vip_stats = {"mode": mode, "inPad": [], "checked": False}
    if mode != "allow":
        smd = [(i, p) for i, p in enumerate(pads) if is_smd_pad(p) and pad_bbox(p)]
        vip_stats["checked"] = bool(pads)
        if not pads:
            findings.add("WARN", "ROUTE_VIA_IN_PAD_CHECK_UNAVAILABLE", "geometry has no pads[]; via-in-pad policy cannot be checked")
        allowed_specs = vip.get("allowed") or []
        evidence = str(vip.get("evidence") or "").strip()
        allow_filled = bool(vip.get("allow_filled", mode in ("filled_only", "allow_filled_only", "restricted")))
        allowed_refs = {str(x) for x in (vip.get("allowed_refs") or [])}
        for v in vias:
            x, y = as_float(v.get("x"), 0), as_float(v.get("y"), 0)
            hit = None
            for i, p in smd:
                if inside((x, y), pad_bbox(p)):
                    hit = (i, p)
                    break  # one via counts once; overlapping pad AABBs are a separate DRC concern
            if hit is not None:
                i, p = hit
                filled = bool(v.get("filled") or v.get("plugged") or v.get("isFilled"))
                ref = str(p.get("ref") or "")
                item = {"x": fmt(x), "y": fmt(y), "viaNet": v.get("net"), "ref": ref, "pad": p.get("pin", p.get("pad")), "padNet": p.get("net"), "filledFlag": filled}
                vip_stats["inPad"].append(item)
                same_net = str(p.get("net") or "") == str(v.get("net") or "")
                if mode == "warn":
                    findings.add("WARN", "ROUTE_VIA_IN_PAD_REVIEW", f"via at ({x:.3f},{y:.3f}) {v.get('net')} lies in SMD pad {ref}.{p.get('pin', p.get('pad'))}", **item)
                    continue
                if mode == "forbid":
                    findings.add("ERROR", "ROUTE_VIA_IN_PAD_FORBIDDEN", f"via at ({x:.3f},{y:.3f}) {v.get('net')} lies in SMD pad {ref}.{p.get('pin', p.get('pad'))}", **item)
                    continue
                if mode in ("filled_only", "allow_filled_only"):
                    if not filled:
                        findings.add("ERROR", "ROUTE_VIA_IN_PAD_UNFILLED", f"unfilled via in SMD pad {ref}.{p.get('pin', p.get('pad'))}", **item)
                    continue
                if mode == "restricted":
                    if filled and allow_filled:
                        findings.add("INFO", "ROUTE_VIA_IN_PAD_FILLED_ALLOWED", f"filled via in pad {ref}.{p.get('pin', p.get('pad'))} allowed by process flag", **item)
                        continue
                    allowed = ref in allowed_refs
                    for spec in allowed_specs:
                        if not isinstance(spec, dict):
                            continue
                        ok = True
                        if spec.get("ref") not in (None, "*", ref):
                            ok = False
                        if spec.get("net") not in (None, "*", str(v.get("net") or "")):
                            ok = False
                        if spec.get("pad") not in (None, "*", str(p.get("pin", p.get("pad")))):
                            ok = False
                        if ok and str(spec.get("reason") or "").strip():
                            allowed = True
                    if allowed and evidence and same_net:
                        findings.add("INFO", "ROUTE_VIA_IN_PAD_RESTRICTED_ALLOWED", f"via in pad {ref}.{p.get('pin', p.get('pad'))} allowed by explicit restricted policy", **item)
                    else:
                        findings.add("ERROR", "ROUTE_VIA_IN_PAD_UNFILLED", f"via in pad {ref}.{p.get('pin', p.get('pad'))} lacks filled flag/explicit process allowance", **item)
                    continue
                findings.add("WARN", "ROUTE_VIA_IN_PAD_POLICY_UNKNOWN", f"unknown via_in_pad.default={mode!r}; treating as warn", **item)

    # Test points.
    tp = policy.get("test_points") or {}
    tp_required = list(tp.get("required_nets") or [])
    tp_missing = []
    tp_stats = {"required": len(tp_required), "presentNets": sorted({str(t.get("net") or "") for t in test_points if t.get("net")})}
    if tp_required:
        have = {str(t.get("net") or "") for t in test_points if t.get("net")}
        for net in tp_required:
            if net not in have:
                tp_missing.append(net)
                findings.add("ERROR", "ROUTE_TEST_POINT_MISSING", f"required test point missing for {net}", net=net)
        allowed_layers = tp.get("layers")
        for t in test_points:
            if str(t.get("net") or "") not in set(tp_required):
                continue
            if allowed_layers and not layer_is(t.get("layer"), allowed_layers):
                findings.add("ERROR", "ROUTE_TEST_POINT_LAYER_NOT_ALLOWED", f"test point {t.get('ref') or ''} for {t.get('net')} is on layer {t.get('layer')} not in {allowed_layers}", net=t.get("net"), layer=t.get("layer"))
            if tp.get("require_accessible") is True and t.get("accessible") is False:
                findings.add("ERROR", "ROUTE_TEST_POINT_NOT_ACCESSIBLE", f"test point {t.get('ref') or ''} for {t.get('net')} marked inaccessible", net=t.get("net"))

    # Assembly-side plan.
    asm = policy.get("assembly") or {}
    bottom_refs = []
    for c in components:
        layer = c.get("layer")
        if layer in BOTTOM_LAYERS or (isinstance(layer, str) and layer.lower() in ("bottom", "bot", "b")):
            bottom_refs.append(str(c.get("ref") or c.get("id") or "?"))
    if isinstance(asm, dict) and asm:
        allowed = asm.get("allowed_sides") or ["top", "bottom"]
        plan = asm.get("plan")
        if asm.get("require_recorded_plan") and not plan:
            findings.add("ERROR", "ASSEMBLY_PLAN_MISSING", "assembly.plan must be recorded (top_only or double_sided)")
        if "bottom" in [str(x).lower() for x in allowed] and "top" not in [str(x).lower() for x in allowed]:
            pass
        if bottom_refs:
            if "bottom" not in [str(x).lower() for x in allowed]:
                findings.add("ERROR", "ASSEMBLY_BOTTOM_NOT_APPROVED", f"{len(bottom_refs)} bottom-side component(s) present but assembly.allowed_sides={allowed}", refs=sorted(bottom_refs))
            if plan == "top_only":
                findings.add("ERROR", "ASSEMBLY_BOTTOM_NOT_APPROVED", f"assembly.plan is top_only but bottom-side components exist: {', '.join(sorted(bottom_refs))}", refs=sorted(bottom_refs))
        if plan == "double_sided" and "bottom" not in [str(x).lower() for x in allowed]:
            findings.add("ERROR", "ASSEMBLY_PLAN_CONFLICT", "plan is double_sided but bottom side is not allowed")

    # Stack-up sanity.
    st = policy.get("stackup") or {}
    total_range = st.get("total_mm_range")
    stack_total = None
    if isinstance(geo.get("stackup"), dict):
        stack_total = as_float(geo["stackup"].get("totalThicknessMm", geo["stackup"].get("total_mm")))
    if total_range:
        if stack_total is None:
            findings.add("ERROR", "STACKUP_EVIDENCE_MISSING", "policy requires stack-up total thickness but geometry.stackup.totalThicknessMm is missing")
        elif len(total_range) != 2 or not (total_range[0] - EPS <= stack_total <= total_range[1] + EPS):
            findings.add("ERROR", "STACKUP_TOTAL_OUT_OF_RANGE", f"stack-up total {stack_total}mm outside allowed range {total_range}mm", totalMm=stack_total, rangeMm=total_range)

    # Native DRC sign-off gate.
    signoff = policy.get("signoff") or {}
    drc = geo.get("drc")
    drc_state = None
    drc_violations = []
    if signoff.get("require_native_drc"):
        if not isinstance(drc, dict):
            findings.add("ERROR", "DRC_EVIDENCE_MISSING", "geometry.drc evidence missing; native DRC must actually be executed")
        else:
            drc_state = str(drc.get("state") or "").strip().lower()
            drc_violations = drc.get("violations") or []
            passed_flag = drc.get("passed")
            passed = (drc_state in ("passed", "pass", "ok") or passed_flag is True) and not drc_violations
            if not passed:
                if drc_state in ("", "notchecked", "not_checked", "unchecked", "none", "null") and not drc_violations:
                    findings.add("ERROR", "DRC_NOT_EXECUTED", f"native DRC state is not checked ({drc_state or 'missing'})")
                else:
                    cats = Counter(str(v.get("type", v.get("category", "unknown"))) for v in drc_violations)
                    conn_only = bool(drc_violations) and all(str(v.get("type", v.get("category", ""))).lower() in ("connection error", "connectionerror", "no connection", "no_connection") for v in drc_violations)
                    if conn_only and signoff.get("allow_connection_errors"):
                        findings.add("WARN", "DRC_OPEN_CONNECTIONS_ALLOWED", f"native DRC has {len(drc_violations)} open-connection item(s), allowed only for an intermediate stage", count=len(drc_violations), byType=dict(cats))
                    else:
                        findings.add("ERROR", "DRC_VIOLATIONS", f"native DRC not passed ({len(drc_violations)} violation(s))", count=len(drc_violations), byType=dict(cats), state=drc_state or None)

    # Net summary.
    net_stats = {}
    net_copper_lengths = {}
    for net in sorted(used_nets):
        ls, aa, vv = by_net[net]["lines"], by_net[net]["arcs"], by_net[net]["vias"]
        lengths = []
        for l in ls:
            lengths.append(math.hypot(as_float(l.get("x2"), 0) - as_float(l.get("x1"), 0), as_float(l.get("y2"), 0) - as_float(l.get("y1"), 0)))
        arc_lengths = []
        for a in aa:
            role = str(a.get("arcRole") or a.get("role") or a.get("kind") or "").lower()
            if role in ("teardrop", "tear"):
                continue
            rr = arc_radius(a)
            if rr is not None:
                arc_lengths.append(rr * abs(math.radians(as_float(a.get("angle"), 0) or 0)))
        total_len = sum(lengths) + sum(arc_lengths)
        net_copper_lengths[net] = total_len
        rule = rules_cache.get(net) or {}
        net_stats[net] = {
            "class": (rules_cache.get(net) or {}).get("_class"),
            "lines": len(ls), "arcs": len(aa), "vias": len(vv),
            "layers": sorted({str(x.get("layer")) for x in ls + aa if x.get("layer") is not None}, key=lambda s: (len(s), s)),
            "widthsMm": sorted({fmt(as_float(x.get("w"))) for x in ls + aa if as_float(x.get("w")) is not None}),
            "lineLengthMm": fmt(sum(lengths)),
            "copperLengthMm": fmt(total_len),
            "filledPourLayers": sorted({str(p.get("layer")) for p in pours if str(p.get("net") or "") == net and is_filled_pour(p)}),
        }

    # Length-tuned groups (parallel bus / memory / clock-data groups).
    lt = policy.get("length_tuning") or {}
    length_groups = []
    for group in (lt.get("groups") or []):
        if not isinstance(group, dict):
            continue
        gname = str(group.get("name") or ",".join(str(x) for x in (group.get("nets") or [])))
        gnets = [str(x) for x in (group.get("nets") or [])]
        tol = as_float(group.get("tolerance_mm"))
        lengths = {net: net_copper_lengths.get(net) for net in gnets}
        missing = [net for net, val in lengths.items() if val is None]
        info = {"name": gname, "nets": gnets, "toleranceMm": tol, "lengthsMm": {k: (fmt(v) if v is not None else None) for k, v in lengths.items()}}
        if not gnets:
            findings.add("ERROR", "POLICY_LENGTH_GROUP_EMPTY", f"length_tuning group {gname} has no nets")
            continue
        if missing:
            info["missingNets"] = missing
            findings.add("ERROR", "ROUTE_LENGTH_GROUP_NET_MISSING", f"length group {gname} references routed-net length missing for {missing}", group=gname, missing=missing)
        present = {k: v for k, v in lengths.items() if v is not None}
        if tol is None or tol < 0:
            findings.add("ERROR", "POLICY_LENGTH_TOLERANCE_INVALID", f"length group {gname} requires tolerance_mm >= 0", group=gname)
        if present and tol is not None and tol >= 0:
            spread = max(present.values()) - min(present.values())
            info.update({"minMm": fmt(min(present.values())), "maxMm": fmt(max(present.values())), "spreadMm": fmt(spread), "ok": spread <= tol + EPS})
            if spread > tol + EPS:
                findings.add("ERROR", "ROUTE_LENGTH_GROUP_SKEW_EXCEEDED", f"length group {gname}: spread {spread:.3f}mm > tolerance {tol}mm", **{k: v for k, v in info.items() if k != "name"})
            else:
                findings.add("INFO", "ROUTE_LENGTH_GROUP_OK", f"length group {gname}: spread {spread:.3f}mm <= {tol}mm", **{k: v for k, v in info.items() if k != "name"})
        length_groups.append(info)

    # Explicit waivers only downgrade errors with a reason; never hide warnings.
    apply_waivers(findings, policy)

    out = {
        "schema": "lceda-pcb-routing-policy-audit-v1",
        "ok": not findings.errors,
        "verdict": "PASS" if not findings.errors else "FAIL",
        "policy": {"name": policy.get("name"), "schema": policy.get("schema"), "scope": policy.get("scope")},
        "counts": {
            "errors": len(findings.errors), "warnings": len(findings.warnings), "infos": len(findings.infos), "waived": len(findings.waived),
            "errors_by_code": dict(Counter(e["code"] for e in findings.errors)),
            "warnings_by_code": dict(Counter(w["code"] for w in findings.warnings)),
        },
        "summary": {
            "netsRouted": len(used_nets), "netRules": len(nets_map),
            "lines": len(lines), "arcs": len(arcs), "vias": len(vias), "pours": len(pours), "pads": len(pads),
            "bottomComponentRefs": sorted(bottom_refs), "viaInPad": len(vip_stats["inPad"]),
            "teardrops": len(teardrops), "coincidentViaGroups": len(coincident_groups), "coincidentViaExcess": sum(g["excess"] for g in coincident_groups),
            "overlappingViaHoles": len(overlapping_holes),
            "drcState": drc_state, "stackupTotalMm": stack_total, "testPointsMissing": tp_missing,
        },
        "errors": findings.errors, "warnings": findings.warnings, "infos": findings.infos, "waived": findings.waived,
        "nets": net_stats,
        "checks": {"viaInPad": vip_stats, "testPoints": tp_stats,
                   "viaIntegrity": {"coincidentGroups": coincident_groups, "overlappingHoles": overlapping_holes,
                                    "coincidentToleranceMm": coincident_tol, "minHoleToHoleMm": min_hole_gap},
                   "teardrops": {"count": len(teardrops), "byLayer": dict(Counter(str(t.get("layer")) for t in teardrops if isinstance(t, dict)))},
                   "lengthTuning": length_groups,
                   "planeNetsByLayer": {str(layer): sorted({str(p.get("net") or "") for p in pours if str(p.get("layer")) == str(layer) and is_filled_pour(p)}) for layer in sorted({str(p.get("layer")) for p in pours if is_filled_pour(p)})}},
    }
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--geometry", required=True, help="geometry JSON (or YAML) with mm coordinates, optional pours/pads/testPoints/components/stackup/drc")
    ap.add_argument("--policy", default=str(Path(__file__).resolve().parents[2] / "rules" / "pcb-routing-policy.yaml"), help="project routing policy YAML/JSON")
    ap.add_argument("--out", help="write JSON report here; otherwise print to stdout")
    args = ap.parse_args(argv)
    geo = load_document(args.geometry)
    policy = load_document(args.policy)
    result = audit(geo, policy)
    text = json.dumps(result, ensure_ascii=False, indent=1) + "\n"
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
