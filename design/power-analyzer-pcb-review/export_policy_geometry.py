#!/usr/bin/env python3
"""Export the reviewed target PCB source into the generic routing-audit geometry schema.

Read-only; uses the original .epcb2 plus saved API pads/DRC probes in this folder.
This is review evidence, not a general EDA exporter (adapters for another board
must supply the same mm geometry fields documented in docs/pcb-routing-policy.md).
"""
from __future__ import annotations
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = Path(r"D:\666WorkSpace\LCEDA_WorkSpace\便携电源质量分析仪\pcb\PCB1.epcb2")
MM = 0.0254


def main():
    recs = []
    active = False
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
    out = {"lines": [], "arcs": [], "vias": [], "pours": [], "pads": [], "components": [], "testPoints": []}
    for h, pl in recs:
        t = h.get("type")
        if t == "LINE":
            out["lines"].append({"id": h["id"], "net": pl.get("netName", ""), "layer": pl["layerId"],
                                 "x1": round(pl["startX"] * MM, 5), "y1": round(pl["startY"] * MM, 5),
                                 "x2": round(pl["endX"] * MM, 5), "y2": round(pl["endY"] * MM, 5), "w": round(pl["width"] * MM, 5)})
        elif t == "ARC":
            out["arcs"].append({"id": h["id"], "net": pl.get("netName", ""), "layer": pl["layerId"],
                                "x1": round(pl["startX"] * MM, 5), "y1": round(pl["startY"] * MM, 5),
                                "x2": round(pl["endX"] * MM, 5), "y2": round(pl["endY"] * MM, 5),
                                "angle": pl["angle"], "w": round(pl["width"] * MM, 5), "arcType": pl.get("arcType")})
        elif t == "VIA":
            out["vias"].append({"id": h["id"], "net": pl.get("netName", ""), "x": round(pl["centerX"] * MM, 5), "y": round(pl["centerY"] * MM, 5),
                                "dia": round(pl["viaDiameter"] * MM, 5), "hole": round(pl["holeDiameter"] * MM, 5),
                                "type": pl.get("viaType"), "filled": False})
        elif t == "POUR":
            out["pours"].append({"id": h["id"], "net": pl.get("netName", ""), "layer": pl["layerId"],
                                 "kind": "pour", "name": pl.get("name"), "filled": fills.get(h["id"], 0) > 0,
                                 "fillCount": fills.get(h["id"], 0)})
        elif t == "LAYER_FILL":
            for idx, item in enumerate(pl.get("fill") or []):
                out["pours"].append({"id": f"{h['id']}#{idx}", "net": item.get("netName", ""), "layer": item.get("layerId"),
                                     "kind": "plane", "name": f"InnerPlane{idx}", "filled": bool(item.get("path"))})
        elif t == "COMPONENT":
            out["components"].append({"ref": h["id"], "layer": pl.get("layerId")})
    # Use readable designators for components.
    attrs = {}
    for h, pl in recs:
        if h.get("type") == "ATTR" and pl.get("parentId") and pl.get("key") == "Designator":
            attrs[pl["parentId"]] = pl.get("value")
    for c in out["components"]:
        c["ref"] = attrs.get(c["ref"], c["ref"])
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
        if str(p["ref"]).startswith("TP") and is_smd:
            out["testPoints"].append({"ref": p["ref"], "net": p.get("net", ""), "x": round(p["x"], 4), "y": round(p["y"], 4), "layer": p["layer"]})
    probe = json.loads((HERE / "probe-output.json").read_text(encoding="utf-8-sig"))["value"]
    out["stackup"] = {"totalThicknessMm": round(probe["pcb"]["stackup"]["totalThickness"] * MM, 6), "unitSource": probe["pcb"]["stackup"]["unit"]}
    out["drc"] = {"state": probe["pcb"]["drcResult"].get("state"), "violations": probe["drc"] or [], "ruleName": probe["pcb"].get("ruleName")}
    out["source"] = {"pcb": str(SRC), "units": "mm", "note": "Read-only source export; via.filled=false means no fill evidence in source, not proof of unfilled fab process."}
    (HERE / "target-geometry.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"ok": True, "lines": len(out["lines"]), "arcs": len(out["arcs"]), "vias": len(out["vias"]), "pours": len(out["pours"]),
                      "pads": len(out["pads"]), "testPoints": len(out["testPoints"]), "stackupTotalMm": out["stackup"]["totalThicknessMm"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
