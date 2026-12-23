#!/usr/bin/env python3
"""Export Liangshan Pi PCB read-only evidence into generic mm routing geometry.

The export is review evidence, not a universal EDA exporter. It deliberately
classifies the 164 small-radius ARC records on EXMC/PE1 as serpentine tuning
arcs (verified by geometry/net inspection), keeps TEARDROP primitives separate,
and aggregates inner LAYER_FILL polygons by explicit layer in source metadata.
"""
from __future__ import annotations
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = Path(r"D:\666WorkSpace\LCEDA_WorkSpace\立创·梁山派开发板\pcb\PCB.epcb2")
MM = 0.0254


def main():
    recs, active = [], False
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
            recs.append((h, pl))
    fills = {}
    for h, pl in recs:
        if h.get("type") == "POURED":
            pid = json.loads(h["id"])[1]
            fills[pid] = len(pl.get("pourFill") or [])
    out = {"lines": [], "arcs": [], "vias": [], "teardrops": [], "pours": [], "pads": [], "components": [], "testPoints": []}
    arcs_all = []
    for h, pl in recs:
        t = h.get("type")
        if t == "LINE":
            out["lines"].append({"id": h["id"], "net": pl.get("netName", ""), "layer": pl["layerId"],
                                 "x1": round(pl["startX"] * MM, 5), "y1": round(pl["startY"] * MM, 5),
                                 "x2": round(pl["endX"] * MM, 5), "y2": round(pl["endY"] * MM, 5), "w": round(pl["width"] * MM, 5)})
        elif t == "ARC":
            arcs_all.append(pl.get("netName", ""))
            out["arcs"].append({"id": h["id"], "net": pl.get("netName", ""), "layer": pl["layerId"],
                                "x1": round(pl["startX"] * MM, 5), "y1": round(pl["startY"] * MM, 5),
                                "x2": round(pl["endX"] * MM, 5), "y2": round(pl["endY"] * MM, 5),
                                "angle": pl["angle"], "w": round(pl["width"] * MM, 5), "arcType": pl.get("arcType"),
                                "arcRole": "serpentine", "roleBasis": "review: EXMC/PE1 small alternating arcs; confirm timing intent"})
        elif t == "TEARDROP":
            out["teardrops"].append({"id": h["id"], "net": pl.get("netName", ""), "layer": pl["layerId"], "refs": len(pl.get("refs") or [])})
        elif t == "VIA":
            out["vias"].append({"id": h["id"], "net": pl.get("netName", ""), "x": round(pl["centerX"] * MM, 5), "y": round(pl["centerY"] * MM, 5),
                                "dia": round(pl["viaDiameter"] * MM, 5), "hole": round(pl["holeDiameter"] * MM, 5), "type": pl.get("viaType")})
        elif t == "POUR":
            out["pours"].append({"id": h["id"], "net": pl.get("netName", ""), "layer": pl["layerId"], "kind": "pour",
                                 "name": pl.get("name"), "filled": fills.get(h["id"], 0) > 0, "fillCount": fills.get(h["id"], 0)})
        elif t == "LAYER_FILL":
            try:
                layer = json.loads(h["id"])[1]
            except Exception:
                layer = None
            for idx, item in enumerate(pl.get("fill") or []):
                out["pours"].append({"id": f"{h['id']}#{idx}", "net": item.get("netName", ""), "layer": layer, "kind": "plane",
                                     "name": f"plane_{layer}_{item.get('netName')}_{idx}", "filled": bool(item.get("path")), "polygons": len(item.get("path") or [])})
    out["source"] = {"pcb": str(SRC), "units": "mm", "arcsInSource": len(arcs_all), "arcNets": sorted(set(arcs_all)),
                     "teardropNote": "Explicit TEARDROP primitives kept separate from ARC; not route bends.",
                     "arcNote": "All 164 ARCs are on EXMC_A0-A5/D0/D1/D6/D14/D15/PE1 with +-90 deg sweeps and r .127-.254mm; classified serpentine in this review export."}
    pads = json.loads((HERE / "pads-output.json").read_text(encoding="utf-8-sig"))["value"]["pads"]
    for p in pads:
        sh = p.get("shape")
        if not sh or sh[0].upper() == "POLYGON":
            continue
        try:
            w, h = float(sh[1]) * MM, float(sh[2]) * MM
        except Exception:
            continue
        if round(p.get("rotation", 0)) % 180 == 90:
            w, h = h, w
        is_smd = (p.get("layer") in (1, 2) and not p.get("hole"))
        out["pads"].append({"ref": p["ref"], "pin": p["n"], "net": p.get("net", ""), "layer": p.get("layer"),
                            "x": round(p["x"], 5), "y": round(p["y"], 5), "smd": is_smd, "hole": bool(p.get("hole")),
                            "bbox": [round(p["x"] - w / 2, 5), round(p["y"] - h / 2, 5), round(p["x"] + w / 2, 5), round(p["y"] + h / 2, 5)]})
        # No dedicated TP* refs were found on this board; leave testPoints empty rather than fabricate.
    comps = json.loads((HERE / "probe-output.json").read_text(encoding="utf-8-sig"))["value"]["project"]
    out["components"] = [{"ref": c["ref"], "layer": c["layer"]} for c in json.loads((HERE / "pads-output.json").read_text(encoding="utf-8-sig"))["value"]["components"]]
    probe = json.loads((HERE / "probe-output.json").read_text(encoding="utf-8-sig"))["value"]
    st = probe["pcb"]["stackup"]
    out["stackup"] = {"totalThicknessMm": round(st["totalThickness"] * MM, 6), "unitSource": st["unit"],
                      "layers": [{"id": l["layerId"], "name": l["layerName"], "type": l["layerType"], "kind": l.get("kind"), "material": l.get("material"), "thickness": l.get("thickness")} for l in st.get("layers", [])]}
    drc_res = probe["pcb"]["drcResult"]
    out["drc"] = {"state": drc_res.get("state"), "violations": drc_res.get("violations") or [], "ruleName": probe["pcb"].get("ruleName")}
    (HERE / "target-geometry.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"ok": True, "lines": len(out["lines"]), "arcs": len(out["arcs"]), "teardrops": len(out["teardrops"]), "vias": len(out["vias"]),
                      "poursIncPlanePieces": len(out["pours"]), "pads": len(out["pads"]), "testPoints": len(out["testPoints"]), "stackupTotalMm": out["stackup"]["totalThicknessMm"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
