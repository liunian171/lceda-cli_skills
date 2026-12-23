#!/usr/bin/env python3
"""Read-only wiring-logic analysis from the Liangshan Pi review geometry.

Outputs wiring-logic.json: approximate same-net topology (endpoints + pad boxes
+ via copper radius), same-layer track-edge gap distribution between different
nets (straight LINEs only) and Top/Bottom different-net crossing counts.
Approximate connectivity research only — not an EDA/DRC replacement.
"""
from __future__ import annotations
import collections
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent


def analyze_topology(geo, pads_raw):
    TOL = 0.03
    by = collections.defaultdict(lambda: {"lines": [], "arcs": [], "vias": [], "pins": {}})
    for l in geo["lines"]:
        by[l["net"]]["lines"].append(l)
    for a in geo["arcs"]:
        by[a["net"]]["arcs"].append(a)
    for v in geo["vias"]:
        by[v["net"]]["vias"].append(v)
    pins = []
    for p in pads_raw:
        if not p["net"]:
            continue
        sh = p.get("shape")
        if sh and sh[0].upper() == "POLYGON":
            w = h = 0.6
        else:
            w, h = float(sh[1]) * 0.0254, float(sh[2]) * 0.0254
            if round(p.get("rotation", 0)) % 180 == 90:
                w, h = h, w
        pins.append({"ref": p["ref"], "pin": str(p["n"]), "net": p["net"], "layer": p["layer"], "x": p["x"], "y": p["y"],
                     "x0": p["x"] - w / 2, "x1": p["x"] + w / 2, "y0": p["y"] - h / 2, "y1": p["y"] + h / 2})
    for p in pins:
        key = (p["ref"], p["pin"])
        d = by[p["net"]]["pins"]
        if key not in d:
            d[key] = {"ref": p["ref"], "pin": p["pin"], "net": p["net"], "shapes": []}
        d[key]["shapes"].append(p)

    class UF:
        def __init__(self):
            self.p = {}
        def find(self, x):
            self.p.setdefault(x, x)
            while self.p[x] != x:
                self.p[x] = self.p[self.p[x]]
                x = self.p[x]
            return x
        def union(self, a, b):
            ra, rb = self.find(a), self.find(b)
            if ra != rb:
                self.p[rb] = ra

    stats, details = {}, {}
    for net, d in by.items():
        uf = UF()
        pts = []
        def addpt(layer, x, y, tag="ep"):
            pts.append((layer, x, y, tag))
            return len(pts) - 1
        line_ev, arc_ev, via_ev = [], [], []
        for l in d["lines"]:
            line_ev.append((addpt(l["layer"], l["x1"], l["y1"]), addpt(l["layer"], l["x2"], l["y2"]), l))
        for a in d["arcs"]:
            arc_ev.append((addpt(a["layer"], a["x1"], a["y1"]), addpt(a["layer"], a["x2"], a["y2"]), a))
        for v in d["vias"]:
            via_ev.append((addpt(1, v["x"], v["y"], "via"), addpt(2, v["x"], v["y"], "via"), v))
        pin_nodes = {}
        for key, pin in d["pins"].items():
            pk = ("PIN", net, key[0], key[1])
            uf.find(pk)
            pin_nodes[pk] = pin
            for idx, (layer, x, y, tag) in enumerate(pts):
                for sh in pin["shapes"]:
                    if sh["layer"] == 12 or sh["layer"] == layer:
                        if sh["x0"] - 0.01 <= x <= sh["x1"] + 0.01 and sh["y0"] - 0.01 <= y <= sh["y1"] + 0.01:
                            uf.union(idx, pk)
        # endpoint-to-endpoint tiny clustering, and endpoint-to-via copper radius attachment
        for i, (li, xi, yi, ti) in enumerate(pts):
            for j in range(i + 1, len(pts)):
                lj, xj, yj, tj = pts[j]
                if li != lj:
                    continue
                dxy = math.hypot(xi - xj, yi - yj)
                if ti == "via" or tj == "via":
                    if dxy <= 0.28:
                        uf.union(i, j)
                elif dxy <= TOL:
                    uf.union(i, j)
        adj = collections.defaultdict(set)
        edge_count = 0
        def addedge(u, v):
            nonlocal edge_count
            ru, rv = uf.find(u), uf.find(v)
            if ru != rv:
                adj[ru].add(rv)
                adj[rv].add(ru)
                edge_count += 1
        for a, b, _ in line_ev + arc_ev + via_ev:
            addedge(a, b)
        roots = {uf.find(i) for i in range(len(pts))} | {uf.find(pk) for pk in pin_nodes}
        verts = roots | set(adj)
        seen, comps = set(), []
        for v in verts:
            if v in seen:
                continue
            st = [v]
            seen.add(v)
            cc = []
            while st:
                x = st.pop()
                cc.append(x)
                for y in adj.get(x, ()):
                    if y not in seen:
                        seen.add(y)
                        st.append(y)
            comps.append(cc)
        deg = {v: len(adj.get(v, ())) for v in verts}
        pinlabel = collections.defaultdict(list)
        for pk, pin in pin_nodes.items():
            pinlabel[uf.find(pk)].append(f"{pin['ref']}.{pin['pin']}")
        branches = [v for v in verts if deg[v] >= 3]
        leaves = [v for v in verts if deg[v] == 1]
        stats[net] = {
            "pins": len(pin_nodes), "components": len(comps),
            "trackComponents": sum(1 for cc in comps if any(deg.get(v, 0) > 0 for v in cc)),
            "nodes": len(verts), "edges": edge_count, "branches": len(branches), "leaves": len(leaves),
            "cycleRank": edge_count - len(verts) + len(comps), "vias": len(d["vias"]),
        }
        details[net] = {
            "components": [
                {"nodes": len(cc), "pads": sorted(x for v in cc for x in pinlabel.get(v, [])),
                 "branchDegrees": sorted([deg[v] for v in cc if deg[v] >= 3], reverse=True)}
                for cc in comps
            ]
        }
    return {"nets": len(stats), "branchingNets": sum(1 for s in stats.values() if s["branches"] > 0),
            "stats": stats, "details": details}


def segdist(a, b, c, d):
    def ptseg(p, q, r):
        vx, vy = r[0] - q[0], r[1] - q[1]
        wx, wy = p[0] - q[0], p[1] - q[1]
        l2 = vx * vx + vy * vy
        t = 0 if l2 == 0 else max(0, min(1, (wx * vx + wy * vy) / l2))
        return math.hypot(p[0] - q[0] - t * vx, p[1] - q[1] - t * vy)
    def orient(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    o1, o2, o3, o4 = orient(a, b, c), orient(a, b, d), orient(c, d, a), orient(c, d, b)
    if ((o1 > 0 and o2 < 0) or (o1 < 0 and o2 > 0)) and ((o3 > 0 and o4 < 0) or (o3 < 0 and o4 > 0)):
        return 0.0
    return min(ptseg(a, c, d), ptseg(b, c, d), ptseg(c, a, b), ptseg(d, a, b))


def analyze_spacing(geo):
    segs = []
    for l in geo["lines"]:
        p1, p2 = (l["x1"], l["y1"]), (l["x2"], l["y2"])
        if math.hypot(p2[0] - p1[0], p2[1] - p1[1]) < 0.005:
            continue
        segs.append({"id": l["id"], "net": l["net"], "layer": l["layer"], "a": p1, "b": p2, "w": l["w"],
                     "bb": (min(p1[0], p2[0]), min(p1[1], p2[1]), max(p1[0], p2[0]), max(p1[1], p2[1]))})
    nearest = {s["id"]: None for s in segs}
    pairs = []
    for layer in (1, 2):
        arr = [s for s in segs if s["layer"] == layer]
        for i in range(len(arr)):
            A = arr[i]
            ba = A["bb"]
            for j in range(i + 1, len(arr)):
                B = arr[j]
                if A["net"] == B["net"]:
                    continue
                bb = B["bb"]
                dx = max(ba[0] - bb[2], bb[0] - ba[2], 0)
                dy = max(ba[1] - bb[3], bb[1] - ba[3], 0)
                if dx > 1.0 or dy > 1.0:
                    continue
                gap = segdist(A["a"], A["b"], B["a"], B["b"]) - (A["w"] + B["w"]) / 2
                gap = max(0.0, gap)
                if gap <= 1.0:
                    if nearest[A["id"]] is None or gap < nearest[A["id"]][0]:
                        nearest[A["id"]] = (gap, B["net"], B["id"])
                    if nearest[B["id"]] is None or gap < nearest[B["id"]][0]:
                        nearest[B["id"]] = (gap, A["net"], A["id"])
                    if gap <= 0.5:
                        pairs.append((gap, A["net"], B["net"], A["id"], B["id"], layer, A["w"], B["w"]))
    gaps = [p[0] for p in pairs]
    summary = {"method": "straight LINE segments only on same layer; edge gap = centerline distance - half widths; arcs/teardrops/pads/vias/planes excluded",
               "segmentsAnalyzed": len(segs), "nearestDistributionMaxGapMm": 1.0,
               "minTrackEdgeGapMm": round(min(gaps), 5) if gaps else None,
               "pairCountsAtOrBelowMm": {str(t): sum(1 for x in gaps if x <= t + 1e-9) for t in (0.0, 0.10, 0.127, 0.15, 0.1524, 0.16, 0.20, 0.25, 0.30, 0.40, 0.50)},
               "nearestTrackCountsAtOrBelowMm": {str(t): sum(1 for v in nearest.values() if v and v[0] <= t + 1e-9) for t in (0.1524, 0.16, 0.20, 0.25, 0.30, 0.40, 0.50, 1.0)},
               "segmentsWithNearestAtOrBelow1mm": sum(1 for v in nearest.values() if v),
               "closestPairs": [{"gapMm": round(p[0], 4), "nets": [p[1], p[2]], "ids": [p[3], p[4]], "layer": p[5], "widthsMm": [p[6], p[7]]} for p in sorted(pairs)[:20]],
               "gapAtExactly1524umPairs": sum(1 for x in gaps if abs(x - 0.1524) < 1e-4)}

    def cross(a, b, c, d):
        def o(p, q, r):
            return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
        o1, o2, o3, o4 = o(a, b, c), o(a, b, d), o(c, d, a), o(c, d, b)
        return ((o1 > 1e-9 and o2 < -1e-9) or (o1 < -1e-9 and o2 > 1e-9)) and ((o3 > 1e-9 and o4 < -1e-9) or (o3 < -1e-9 and o4 > 1e-9))
    top = [s for s in segs if s["layer"] == 1]
    bot = [s for s in segs if s["layer"] == 2]
    cnt = 0
    bynet = collections.Counter()
    for a in top:
        ax0, ax1 = sorted((a["a"][0], a["b"][0])); ay0, ay1 = sorted((a["a"][1], a["b"][1]))
        for b in bot:
            if a["net"] == b["net"]:
                continue
            bx0, bx1 = sorted((b["a"][0], b["b"][0])); by0, by1 = sorted((b["a"][1], b["b"][1]))
            if max(ax0, bx0) > min(ax1, bx1) + 1e-9 or max(ay0, by0) > min(ay1, by1) + 1e-9:
                continue
            if cross(a["a"], a["b"], b["a"], b["b"]):
                cnt += 1
                bynet[tuple(sorted((a["net"], b["net"])))] += 1
    summary["topBottomDifferentNetStraightCrossings"] = cnt
    summary["topBottomDifferentNetUniquePairs"] = len(bynet)
    return summary


def main():
    geo = json.loads((HERE / "target-geometry.json").read_text(encoding="utf-8"))
    pads_raw = json.loads((HERE / "pads-output.json").read_text(encoding="utf-8-sig"))["value"]["pads"]
    topo = analyze_topology(geo, pads_raw)
    examples = {}
    for n in ["EXMC_D0", "EXMC_D2", "EXMC_A0", "EXMC_NWE", "LCD_CLK", "LCD_R4", "RESET", "BOOT0", "PE1", "3V3", "GND"]:
        examples[n] = {"stats": topo["stats"][n], "components": topo["details"][n]["components"] if n not in ("3V3", "GND") else topo["details"][n]["components"][:8]}
    out = {
        "sameNetTopology": {"method": "endpoint clusters tol .03mm; endpoint attached to pad AABB (same net) or via copper radius .28mm; via connects layer1<->2; graph on clustered endpoints/pad pins. Serpentine arcs included as edges. Approximate research graph, not EDA connectivity/DRC signoff.",
                           "netCount": topo["nets"], "branchingNets": topo["branchingNets"], "examples": examples,
                           "trackComponentCountDistribution": dict(collections.Counter(s["trackComponents"] for s in topo["stats"].values())),
                           "componentCountDistribution": dict(collections.Counter(s["components"] for s in topo["stats"].values()))},
        "differentNetSpacing": analyze_spacing(geo),
    }
    (HERE / "wiring-logic.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"ok": True, "branchingNets": topo["branchingNets"], "minTrackEdgeGapMm": out["differentNetSpacing"]["minTrackEdgeGapMm"],
                      "topBottomCrossings": out["differentNetSpacing"]["topBottomDifferentNetStraightCrossings"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
