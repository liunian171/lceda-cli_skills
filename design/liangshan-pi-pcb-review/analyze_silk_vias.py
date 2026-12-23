#!/usr/bin/env python3
"""Read-only silk & via-position evidence for the Liangshan Pi PCB review.

Writes silk-via-evidence.json. Via/pad geometry comes from target-geometry.json
(mm); silk comes from raw PCB STRING/ATTR/POLY records. Proximity/fanout is an
approximate electrical geometry study (not DRC).
"""
from __future__ import annotations
import collections
import json
import math
import statistics
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = Path(r"D:\666WorkSpace\LCEDA_WorkSpace\立创·梁山派开发板\pcb\PCB.epcb2")
MM = 0.0254


def raw_records():
    out, active = [], False
    for line in SRC.open(encoding="utf-8"):
        a, _, b = line.strip().partition("||")
        try:
            h = json.loads(a)
            pl = json.loads(b.rstrip("|")) if b.rstrip("|") else {}
        except Exception:
            continue
        if h.get("type") == "DOCHEAD":
            active = pl.get("docType") == "PCB"
        if active:
            out.append((h, pl))
    return out


def norm_angle(a):
    return round(float(a or 0) % 360, 1)


def pct(values):
    vals = sorted(values)
    if not vals:
        return {}
    def q(p):
        return vals[min(len(vals) - 1, int((len(vals) - 1) * p))]
    return {"n": len(vals), "minMm": round(vals[0], 3), "medianMm": round(statistics.median(vals), 3),
            "p75Mm": round(q(.75), 3), "p95Mm": round(q(.95), 3), "maxMm": round(vals[-1], 3)}


def main():
    recs = raw_records()
    R = lambda t: [(h, pl) for h, pl in recs if h["type"] == t]
    attrs, strings, polys = R("ATTR"), R("STRING"), R("POLY")
    silk = {"componentAttributes": {}, "visibleStringsByLayer": {}, "topStrings": [], "bottomStringsSummary": {}, "polylines": {}}
    silk["componentAttributes"] = {
        "count": len(attrs), "valueVisibleCount": sum(1 for h, pl in attrs if pl.get("valueVisible")),
        "keyVisibleCount": sum(1 for h, pl in attrs if pl.get("keyVisible")),
        "keys": dict(collections.Counter(pl.get("key") for h, pl in attrs)),
        "fontSizeMilCounts": {str(k): v for k, v in collections.Counter(pl.get("fontSize") for h, pl in attrs).items()},
        "note": "All board-level ATTRs have valueVisible=false/keyVisible=false; automatic refdes/device/footprint attributes are hidden in this import.",
    }
    for layer in (3, 4):
        arr = [pl for h, pl in strings if pl.get("layerId") == layer]
        summary = {
            "count": len(arr),
            "fontSizeMilCounts": {str(k): v for k, v in sorted(collections.Counter(pl["fontSize"] for pl in arr).items())},
            "fontSizeMmCounts": {str(round(k * MM, 3)): v for k, v in sorted(collections.Counter(pl["fontSize"] for pl in arr).items())},
            "strokeWidthMilCounts": {str(k): v for k, v in sorted(collections.Counter(pl["strokeWidth"] for pl in arr).items())},
            "strokeWidthMmCounts": {str(round(k * MM, 3)): v for k, v in sorted(collections.Counter(pl["strokeWidth"] for pl in arr).items())},
            "angleMod360Counts": {str(k): v for k, v in collections.Counter(norm_angle(pl.get("angle")) for pl in arr).items()},
            "originCounts": dict(collections.Counter(pl.get("origin") for pl in arr)),
            "fontFamilyCounts": dict(collections.Counter(pl.get("fontFamily") for pl in arr)),
            "mirrorCounts": dict(collections.Counter(str(pl.get("mirror")) for pl in arr)),
            "reverseCounts": dict(collections.Counter(str(pl.get("reverse")) for pl in arr)),
        }
        silk["visibleStringsByLayer"][str(layer)] = summary
        if layer == 3:
            silk["topStrings"] = [{"id": h["id"], "text": pl["text"], "xMm": round(pl["x"] * MM, 2), "yMm": round(pl["y"] * MM, 2),
                                   "fontMil": pl["fontSize"], "fontMm": round(pl["fontSize"] * MM, 3), "strokeMm": round(pl["strokeWidth"] * MM, 3),
                                   "angleMod360": norm_angle(pl.get("angle")), "origin": pl.get("origin"), "font": pl.get("fontFamily")} for h, pl in strings if pl.get("layerId") == 3]
        else:
            rows = sorted({round(pl["y"] * MM, 2) for pl in arr})
            # Header pad rows (read from pads-output for P1/P2)
            pads_v = json.loads((HERE / "pads-output.json").read_text(encoding="utf-8-sig"))["value"]["pads"]
            header_rows = sorted({round(p["y"], 2) for p in pads_v if p["ref"] in ("P1", "P2")})
            silk["bottomStringsSummary"] = {
                "note": "All Bottom-side STRINGs are horizontal (angle 0) in source; bottom layer itself supplies mirroring when viewed from Top. Origin RIGHT_MIDDLE/LEFT_MIDDLE align labels on the two sides of the header zones.",
                "yRowsCount": len(rows), "yMinMm": rows[0], "yMaxMm": rows[-1],
                "rowPitchMm": sorted(round(rows[i + 1] - rows[i], 2) for i in range(len(rows) - 1)),
                "headerPadRowsCount": len(header_rows),
                "stringRowMatchesHeaderPadYWithin0_05mm": sum(1 for y in rows if any(abs(y - h) <= .05 for h in header_rows)),
                "stringsAlignedToHeaderPadYWithin0_05mm": sum(1 for pl in arr if any(abs(pl["y"] * MM - h) <= .05 for h in header_rows)),
                "xRangeMm": [round(min(pl["x"] * MM for pl in arr), 2), round(max(pl["x"] * MM for pl in arr), 2)],
                "offHeaderRowStrings": [{"text": pl["text"], "xMm": round(pl["x"] * MM, 2), "yMm": round(pl["y"] * MM, 2)} for pl in arr if not any(abs(pl["y"] * MM - h) <= .05 for h in header_rows)],
            }
    for layer in (3, 4):
        arr = [pl for h, pl in polys if pl.get("layerId") == layer]
        if not arr:
            continue
        silk["polylines"][str(layer)] = {"count": len(arr), "widthMilCounts": {str(round(k, 3)): v for k, v in collections.Counter(pl["width"] for pl in arr).items()},
                                          "widthMmCounts": {str(round(k * MM, 3)): v for k, v in collections.Counter(pl["width"] for pl in arr).items()},
                                          "note": "vector footprint/board silkscreen strokes; bottom has many short 6mil strokes around header label zones, top only two arcs at title/brand area."}

    # ---- Via relationships to same-net pads / tracks ----
    geo = json.loads((HERE / "target-geometry.json").read_text(encoding="utf-8"))
    pads, vias, lines = geo["pads"], geo["vias"], geo["lines"]
    def inside(x, y, b, tol=.01):
        return b[0] - tol <= x <= b[2] + tol and b[1] - tol <= y <= b[3] + tol
    vinfo = []
    for v in vias:
        vx, vy, r = v["x"], v["y"], v["dia"] / 2
        incident, fan = [], []
        for l in lines:
            if l["net"] != v["net"]:
                continue
            d1 = math.hypot(l["x1"] - vx, l["y1"] - vy)
            d2 = math.hypot(l["x2"] - vx, l["y2"] - vy)
            if min(d1, d2) > r + .025:
                continue
            incident.append(l)
            other = (l["x2"], l["y2"]) if d1 <= d2 else (l["x1"], l["y1"])
            for p in pads:
                if p["net"] == v["net"] and p.get("smd") and p.get("layer") == l["layer"] and inside(other[0], other[1], p["bbox"], .02):
                    fan.append((p, l))
        vinfo.append({"v": v, "incident": incident, "fan": fan})
    categories = collections.Counter()
    for i in vinfo:
        if i["fan"]:
            categories["directToSameNetSmdPad"] += 1
        elif i["incident"]:
            categories["midrouteOrBranchNoDirectPad"] += 1
        else:
            categories["noTrackAtVia_planeStitchOrPourOnly"] += 1
    def cat_summary(key):
        arr = [i["v"] for i in vinfo if key(i)]
        return {"count": len(arr), "byNetTop": dict(collections.Counter(v["net"] for v in arr).most_common(12)),
                "viaHoleOuterMilTop": {f"{round(k[0]/.0254,3)}/{round(k[1]/.0254,3)}": n for k, n in collections.Counter((v["hole"], v["dia"]) for v in arr).most_common(6)}}
    via_rel = {"total": len(vias), "viaInPadCount": 0,
               "note": "direct fanout = via center incident to a LINE whose other endpoint lies in same-net same-layer SMD pad AABB; midroute/branch = via has incident same-net track endpoint(s) but no direct pad in one hop; plane/stitch = no same-net LINE endpoint at the via (connected by plane/pours or redundant). Geometry approximation, not DRC.",
               "categories": dict(categories),
               "categorySummary": {"directToPad": cat_summary(lambda i: bool(i["fan"])),
                                   "midroute": cat_summary(lambda i: bool(i["incident"]) and not i["fan"]),
                                   "planeStitch": cat_summary(lambda i: not i["incident"])}}
    stats = []
    for i in vinfo:
        if not i["fan"]:
            continue
        v = i["v"]
        p, l = min(i["fan"], key=lambda pl: math.hypot(pl[1]["x2"] - pl[1]["x1"], pl[1]["y2"] - pl[1]["y1"]))
        L = math.hypot(l["x2"] - l["x1"], l["y2"] - l["y1"])
        stats.append({"via": v, "pad": p, "length": L, "width": l["w"], "centerDist": math.hypot(v["x"] - p["x"], v["y"] - p["y"]),
                      "offsetX": v["x"] - p["x"], "offsetY": v["y"] - p["y"], "lineId": l["id"]})
    via_rel["directFanout"] = {
        "viaOccurrences": len(stats), "uniqueViaCenters": len({(s["via"]["x"], s["via"]["y"]) for s in stats}),
        "stubLength": pct([s["length"] for s in stats]), "centerDistance": pct([s["centerDist"] for s in stats]),
        "stubWidthMmCounts": dict(sorted(collections.Counter(round(s["width"], 4) for s in stats).items())),
        "viaSizeHoleOuterMmCounts": {f"{round(k[0],3)}/{round(k[1],3)}": v for k, v in collections.Counter((s["via"]["hole"], s["via"]["dia"]) for s in stats).items()},
        "directionOctantFromPadToVia": dict(collections.Counter(str((round(math.degrees(math.atan2(s["offsetY"], s["offsetX"])) / 45) * 45) % 360) for s in stats)),
        "cardinalDirectionCount": sum(1 for s in stats if min(abs(s["offsetX"]), abs(s["offsetY"])) < max(abs(s["offsetX"]), abs(s["offsetY"])) * 0.1),
        "byPadRefTop": dict(collections.Counter(s["pad"]["ref"] for s in stats).most_common(25)),
    }
    ref_rows = []
    for ref in ["U1", "U2", "FPC1", "FPC2", "CN1", "CARD1", "U3", "X2", "SW3", "C12", "C13", "C14", "C15", "C16", "C17", "C18", "C23"]:
        arr = [s for s in stats if s["pad"]["ref"] == ref]
        if arr:
            ref_rows.append({"ref": ref, "count": len(arr), "length": pct([s["length"] for s in arr]),
                             "widthMmCounts": {str(k): v for k, v in sorted(collections.Counter(round(s["width"], 4) for s in arr).items())}})
    via_rel["byRef"] = ref_rows
    via_rel["examplesShortest"] = [{"pad": s["pad"]["ref"] + "." + s["pad"]["pin"], "net": s["pad"]["net"], "offsetMm": [round(s["offsetX"], 3), round(s["offsetY"], 3)],
                                    "stubMm": round(s["length"], 3), "stubWidthMm": s["width"], "viaDiaHoleMm": [s["via"]["dia"], s["via"]["hole"]]} for s in sorted(stats, key=lambda s: s["length"])[:12]]
    via_rel["examplesLongest"] = [{"pad": s["pad"]["ref"] + "." + s["pad"]["pin"], "net": s["pad"]["net"], "offsetMm": [round(s["offsetX"], 3), round(s["offsetY"], 3)],
                                   "stubMm": round(s["length"], 3), "stubWidthMm": s["width"]} for s in sorted(stats, key=lambda s: -s["length"])[:8]]
    # Representative U1/U2 direct offsets
    reps = []
    for ref in ("U1", "U2"):
        for s in [x for x in stats if x["pad"]["ref"] == ref][:6]:
            reps.append({"pad": s["pad"]["ref"] + "." + s["pad"]["pin"], "net": s["pad"]["net"], "padCenterMm": [round(s["pad"]["x"], 2), round(s["pad"]["y"], 2)],
                         "viaCenterMm": [round(s["via"]["x"], 2), round(s["via"]["y"], 2)], "offsetMm": [round(s["offsetX"], 2), round(s["offsetY"], 2)], "stubMm": round(s["length"], 2)})
    via_rel["representativeU1U2"] = reps
    out = {"silk": silk, "viaToPadTraceRelation": via_rel}
    (HERE / "silk-via-evidence.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"ok": True, "topStrings": silk["visibleStringsByLayer"]["3"]["count"], "bottomStrings": silk["visibleStringsByLayer"]["4"]["count"],
                      "viaCategories": dict(categories), "fanoutStub": via_rel["directFanout"]["stubLength"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
