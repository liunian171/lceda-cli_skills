#!/usr/bin/env python3
"""Build evidence.json for the Liangshan Pi PCB review (read-only, no EDA access)."""
from __future__ import annotations
import collections
import hashlib
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = Path(r"D:\666WorkSpace\LCEDA_WorkSpace\立创·梁山派开发板\pcb\PCB.epcb2")
MM = 0.0254


def load_records():
    recs, active = [], False
    for i, line in enumerate(SRC.open(encoding="utf-8"), 1):
        a, _, b = line.strip().partition("||")
        try:
            h = json.loads(a)
            pl = json.loads(b.rstrip("|")) if b.rstrip("|") else {}
        except Exception:
            continue
        if h.get("type") == "DOCHEAD":
            active = pl.get("docType") == "PCB"
        if active:
            recs.append((i, h, pl))
    return recs


def radius_mm(a):
    chord = math.hypot(a["endX"] - a["startX"], a["endY"] - a["startY"]) * MM
    theta = abs(math.radians(a["angle"]))
    return chord / (2 * abs(math.sin(theta / 2))) if theta else None


def main():
    recs = load_records()
    R = lambda t: [(h, pl) for _, h, pl in recs if h["type"] == t]
    lines, arcs, teardrops, vias, pours, poured = (R(x) for x in ("LINE", "ARC", "TEARDROP", "VIA", "POUR", "POURED"))
    pads_v = json.loads((HERE / "pads-output.json").read_text(encoding="utf-8-sig"))["value"]
    probe = json.loads((HERE / "probe-output.json").read_text(encoding="utf-8-sig"))["value"]
    audit = json.loads((HERE / "policy-audit-example.json").read_text(encoding="utf-8"))
    pads = pads_v["pads"]
    comps = pads_v["components"]

    # Board outline: extract coordinates from the single layer-11 outline path.
    outline = next(pl for h, pl in R("POLY") if pl.get("layerId") == 11)
    toks = outline["path"]
    pts = []
    i = 0
    while i < len(toks):
        t = toks[i]
        if isinstance(t, (int, float)):
            if i + 1 < len(toks) and isinstance(toks[i + 1], (int, float)):
                pts.append((t * MM, toks[i + 1] * MM)); i += 2; continue
            i += 1; continue
        if t == "ARC":
            # sweep angle, endpoint x, endpoint y (endpoints suffice for bbox here)
            if i + 3 < len(toks) and isinstance(toks[i + 2], (int, float)):
                pts.append((toks[i + 2] * MM, toks[i + 3] * MM)); i += 4; continue
        i += 1
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]

    layer_lines = {}
    for layer in (1, 2):
        ls = [pl for h, pl in lines if pl.get("layerId") == layer]
        layer_lines[str(layer)] = {"lines": len(ls), "nets": len({pl.get("netName") for pl in ls}),
                                    "length_mm": round(sum(math.hypot(pl["endX"] - pl["startX"], pl["endY"] - pl["startY"]) * MM for pl in ls), 1),
                                    "widths_mil": dict(sorted(collections.Counter(round(pl["width"], 3) for pl in ls).items()))}
    # line orientation summary
    orient = collections.defaultdict(lambda: {"count": 0, "length_mm": 0.0})
    for h, pl in lines:
        dx, dy = abs(pl["endX"] - pl["startX"]), abs(pl["endY"] - pl["startY"])
        if dx < .01 and dy < .01: k = "other"
        elif dx > 1e-4 and dy > 1e-4: k = "45deg" if abs(dx - dy) < .01 else "oblique_other"
        elif dx > 1e-4: k = "H"
        else: k = "V"
        key = f"L{pl['layerId']}_{k}"
        orient[key]["count"] += 1
        orient[key]["length_mm"] += math.hypot(dx, dy) * MM
    for k in orient: orient[k]["length_mm"] = round(orient[k]["length_mm"], 1)

    # Arcs.
    arc_nets = collections.Counter(pl["netName"] for h, pl in arcs)
    arc_radii = collections.Counter(round(radius_mm(pl), 3) for h, pl in arcs)
    arc_angles = collections.Counter(round(pl["angle"], 1) for h, pl in arcs)
    arcs_by_net = []
    for net in sorted(arc_nets):
        aa = [pl for h, pl in arcs if pl["netName"] == net]
        arcs_by_net.append({"net": net, "arcs": len(aa), "layers": sorted({pl["layerId"] for pl in aa}),
                            "arcLengthMm": round(sum(radius_mm(pl) * abs(math.radians(pl["angle"])) for pl in aa), 2)})

    # Via classes and coincident groups.
    vias_mm = [(h["id"], pl["netName"], pl["centerX"] * MM, pl["centerY"] * MM, pl["holeDiameter"] * MM, pl["viaDiameter"] * MM) for h, pl in vias]
    via_classes = collections.Counter((round(v[4], 3), round(v[5], 3)) for v in vias_mm)
    # group near-coincident centers using policy tolerance .005mm
    parent = list(range(len(vias_mm)))
    def find(a):
        while parent[a] != a: parent[a] = parent[parent[a]]; a = parent[a]
        return a
    for i in range(len(vias_mm)):
        for j in range(i + 1, len(vias_mm)):
            if math.hypot(vias_mm[i][2] - vias_mm[j][2], vias_mm[i][3] - vias_mm[j][3]) <= .005 + 1e-9:
                ri, rj = find(i), find(j)
                if ri != rj: parent[rj] = ri
    groups = collections.defaultdict(list)
    for i in range(len(vias_mm)): groups[find(i)].append(i)
    dup_groups = []
    for members in groups.values():
        if len(members) > 1:
            a = vias_mm[members[0]]
            dup_groups.append({"x_mm": round(a[2], 4), "y_mm": round(a[3], 4), "count": len(members),
                               "excess": len(members) - 1, "nets": sorted({vias_mm[i][1] for i in members}), "ids": [vias_mm[i][0] for i in members]})
    dup_groups.sort(key=lambda g: (-g["count"], g["x_mm"]))

    fills = {}
    for h, pl in poured:
        pid = json.loads(h["id"])[1]
        fills[pid] = len(pl.get("pourFill") or [])
    pour_rows = [{"id": h["id"], "name": pl.get("name"), "net": pl.get("netName"), "layer": pl["layerId"],
                  "fillCount": fills.get(h["id"], 0), "filled": fills.get(h["id"], 0) > 0, "solid": pl.get("pourType", {}).get("pourType")} for h, pl in pours]
    layer_fill = collections.defaultdict(list)
    for h, pl in R("LAYER_FILL"):
        layer = json.loads(h["id"])[1]
        c = collections.Counter(item.get("netName") for item in pl.get("fill") or [])
        layer_fill[str(layer)] = {"polygonItemsByNet": dict(c), "polygonItemsTotal": sum(c.values())}

    # DRC details.
    vs = probe["pcb"]["drcResult"].get("violations") or []
    drc_groups = collections.Counter((v.get("ruleName"), v.get("errorType"), v.get("obj1Type"), v.get("obj2Type")) for v in vs)
    st = probe["pcb"]["stackup"]
    out = {
        "source": str(SRC), "sourceSha256": hashlib.sha256(SRC.read_bytes()).hexdigest(),
        "project": {"name": "立创·梁山派开发板", "sheets": ["core", "interface"], "boardCount": 1},
        "api_readback_on_identical_copy": {"edaVersion": "lceda-pro 4.1.128", "counts": probe["pcb"]["counts"],
                                            "drcState": probe["pcb"]["drcResult"].get("state"), "drcTotalCount": probe["pcb"]["drcResult"].get("totalCount"),
                                            "drcFailedItems": probe["pcb"]["drcResult"].get("failedItems"), "ruleName": probe["pcb"].get("ruleName"),
                                            "differentialPairs": probe["pcb"].get("differentialPairs"), "usbLengthsMm": probe["pcb"].get("usbLengthsMm")},
        "board": {"outline":"rounded rectangle with 4 corners", "width_mm": round(max(xs)-min(xs),3), "height_mm": round(max(ys)-min(ys),3),
                  "cornerRadius_mm": round(150*MM,3), "originMm": [round(min(xs),3),round(min(ys),3)]},
        "stackup": {"totalThicknessMil": st.get("totalThickness"), "totalThicknessMm": round(st.get("totalThickness",0)*MM,6), "unit": st.get("unit"),
                    "copperLayers": [{"id": l["layerId"], "name": l["layerName"], "kind": l["layerType"], "thicknessMil": l.get("thickness")} for l in st.get("layers",[]) if l.get("kind")=="copper"]},
        "layerFill": dict(layer_fill),
        "components": {"count": len(comps), "top": sum(1 for c in comps if c["layer"]==1), "bottom": sum(1 for c in comps if c["layer"]==2),
                       "bottomRefs": sorted(c["ref"] for c in comps if c["layer"]==2),
                       "identified": {"U1": "GD32F450ZGT6 LQFP144 (schematic attr LCSC Part Name)", "U2": "W9825G6KH-6I SDRAM (schematic Manufacturer Part)", "X1": "32.768 kHz crystal", "X2": "25 MHz crystal"}},
        "lineRouting": {"byLayer": layer_lines, "orientation": dict(orient)},
        "arcs": {"count": len(arcs), "nets": len(arc_nets), "arcNets": dict(arc_nets.most_common()), "byNet": arcs_by_net,
                 "allWidthMil": sorted({round(pl["width"],3) for h,pl in arcs}), "angleHistogram": dict(arc_angles),
                 "radiusMmHistogram": {str(k): v for k,v in arc_radii.most_common()},
                 "totalLengthMm": round(sum(radius_mm(pl)*abs(math.radians(pl["angle"])) for h,pl in arcs),2),
                 "interpretation": "All arcs on EXMC_A0-A5/D0/D1/D6/D14/D15/PE1 are small-radius alternating +-90deg serpentine waves; treat as length-tuning copper, not normal bend; exact timing groups/targets OPEN."},
        "teardrops": {"count": len(teardrops), "byLayer": dict(collections.Counter(pl["layerId"] for h,pl in teardrops)),
                      "nets": len({pl["netName"] for h,pl in teardrops}), "distinctRefs": len({r for h,pl in teardrops for r in (pl.get("refs") or [])})},
        "vias": {"count": len(vias), "nets": len({pl.get("netName") for h,pl in vias}), "gndCount": sum(1 for h,pl in vias if pl.get("netName")=="GND"),
                 "holeMilOuterMilCounts": {f"{round(k[0]/.0254,3)}/{round(k[1]/.0254,3)}": v for k,v in via_classes.items()},
                 "nearCoincidentGroups": dup_groups, "nearCoincidentGroupCount": len(dup_groups), "excessVias": sum(g["excess"] for g in dup_groups),
                 "viaCentersInSmdViasPolicyAudit": audit["summary"].get("viaInPad"), "viaInPadCheck": audit["checks"]["viaInPad"]["checked"]},
        "pours": {"polygonPours": pour_rows, "filledCount": sum(1 for p in pour_rows if p["filled"])},
        "policyAuditExample": {"verdict": audit["verdict"], "errors": audit["counts"]["errors"], "errorsByCode": audit["counts"]["errors_by_code"],
                               "lengthTuning": audit["checks"]["lengthTuning"], "planeNetsByLayer": audit["checks"]["planeNetsByLayer"]},
        "drcViolations": {"total": len(vs), "groups": [{"rule":k[0], "errorType":k[1], "obj1Type":k[2], "obj2Type":k[3], "count":n} for k,n in drc_groups.items()],
                          "raw": [{"ruleName":v.get("ruleName"), "errorType":v.get("errorType"), "obj1":v.get("obj1"), "obj2":v.get("obj2"), "layerIds":v.get("layerIds"), "position":v.get("position")} for v in vs]},
    }
    (HERE / "evidence.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"ok": True, "out": str(HERE / "evidence.json"), "components": len(comps), "lines": len(lines), "arcs": len(arcs), "tears": len(teardrops), "vias": len(vias)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
