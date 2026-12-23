#!/usr/bin/env python3
"""Read-only evidence extraction for the portable power-quality-analyzer PCB.

Reads the original `.epcb2` as text and, when available, the output of
`probe_target.js` / `probe_pads.js` executed on a disposable copy. Writes
`evidence.json` next to this script. It does not call any write API.
"""
from __future__ import annotations
import collections
import hashlib
import json
import math
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = Path(r"D:\666WorkSpace\LCEDA_WorkSpace\便携电源质量分析仪\pcb\PCB1.epcb2")
MM = 0.0254


def records():
    out, active = [], False
    with SRC.open(encoding="utf-8") as f:
        for i, line in enumerate(f, 1):
            a, _, b = line.strip().partition("||")
            try:
                h = json.loads(a)
                pl = json.loads(b.rstrip("|")) if b.rstrip("|") else {}
            except Exception:
                continue
            if h.get("type") == "DOCHEAD":
                active = pl.get("docType") == "PCB"
            if active:
                out.append((i, h, pl))
    return out


def radius_mm(a):
    chord = math.hypot(a["endX"] - a["startX"], a["endY"] - a["startY"]) * MM
    theta = abs(math.radians(a["angle"]))
    return chord / (2 * abs(math.sin(theta / 2))) if theta > 1e-12 else None


def main():
    recs = records()
    R = lambda t: [(h, pl) for _, h, pl in recs if h["type"] == t]
    attrs = collections.defaultdict(dict)
    for h, pl in R("ATTR"):
        if pl.get("parentId"):
            attrs[pl["parentId"]][pl.get("key")] = pl.get("value")
    comps = []
    for h, pl in R("COMPONENT"):
        comps.append({"ref": attrs[h["id"]].get("Designator"), "layer": pl.get("layerId"),
                      "x_mm": round(pl.get("x", 0) * MM, 4), "y_mm": round(pl.get("y", 0) * MM, 4),
                      "angle": pl.get("angle"), "locked": pl.get("locked")})
    comp_layer = collections.Counter(str(c["layer"]) for c in comps)
    bottom = sorted(c["ref"] for c in comps if c["layer"] == 2)

    lines, arcs, vias, pours = R("LINE"), R("ARC"), R("VIA"), R("POUR")
    line_by_layer = {}
    for layer in (1, 2, 16, 15):
        ls = [pl for h, pl in lines if pl.get("layerId") == layer]
        if not ls:
            continue
        line_by_layer[str(layer)] = {
            "lines": len(ls), "nets": len({pl.get("netName") for pl in ls}),
            "length_mm": round(sum(math.hypot(pl["endX"] - pl["startX"], pl["endY"] - pl["startY"]) * MM for pl in ls), 1),
            "widths_mil": dict(sorted(collections.Counter(round(pl["width"], 3) for pl in ls).items())),
        }
    arc_by_layer = {str(layer): dict(collections.Counter(
        str(h.get("arcType")) for h, pl in arcs if pl.get("layerId") == layer)) for layer in (1, 2, 16)}
    arc_by_width = collections.defaultdict(list)
    for h, pl in arcs:
        arc_by_width[round(pl["width"] * MM, 3)].append(radius_mm(pl))
    arc_radius = {}
    for w, rs in sorted(arc_by_width.items()):
        c = collections.Counter(round(r, 2) for r in rs if r is not None)
        arc_radius[str(w)] = {"count": len(rs), "median_mm": round(sorted(rs)[len(rs) // 2], 3),
                              "mode_mm": c.most_common(1)[0][0] if c else None, "mode_n": c.most_common(1)[0][1] if c else 0}

    # Long oblique straight runs (>3.5 mm), using the same threshold as the ESP32-C3 audit.
    long_diag = []
    for h, pl in lines:
        dx, dy = abs(pl["endX"] - pl["startX"]), abs(pl["endY"] - pl["startY"])
        length = math.hypot(dx, dy) * MM
        if dx > 1e-4 and dy > 1e-4 and length > 3.5:
            long_diag.append({"length_mm": round(length, 2), "net": pl["netName"], "layer": pl["layerId"], "width_mm": round(pl["width"] * MM, 3)})
    long_diag.sort(key=lambda x: -x["length_mm"])

    via_nets = collections.Counter(pl.get("netName") for h, pl in vias)
    pour_list = []
    for h, pl in pours:
        if pl["path"] and pl["path"][0][0] == "R":
            x, y, w, hh, ang, rad = pl["path"][0][1:7]
            bbox = {"x0": round(x * MM, 2), "x1": round((x + w) * MM, 2),
                    "y0": round((y - hh) * MM, 2), "y1": round(y * MM, 2)}
        else:
            bbox = None
        pour_list.append({"name": pl.get("name"), "net": pl.get("netName"), "layer": pl.get("layerId"),
                          "fill": pl.get("pourType", {}).get("pourType"), "keepIsland": pl.get("keepIsland"), "bbox_mm": bbox})

    # PAD_NET and actual pad dump.
    pad_net = []
    for h, pl in R("PAD_NET"):
        if pl.get("padNet"):
            try:
                _, cid, pad, _ = json.loads(h["id"])
                pad_net.append({"comp_id": cid, "pad": pad, "net": pl["padNet"]})
            except Exception:
                pass
    # PAD_NET references COMPONENT ids.
    comp_id_ref = {h["id"]: attrs[h["id"]].get("Designator") for h, _ in R("COMPONENT")}
    pins = collections.defaultdict(list)
    for x in pad_net:
        ref = comp_id_ref.get(x["comp_id"])
        if ref:
            pins[x["net"]].append(ref + "." + x["pad"])
    key_nets = {}
    for net in sorted(pins):
        ls = [pl for h, pl in lines if pl.get("netName") == net]
        aa = [pl for h, pl in arcs if pl.get("netName") == net]
        layers = sorted({pl["layerId"] for pl in ls + aa})
        widths = sorted({round(pl["width"] * MM, 3) for pl in ls})
        length = sum(math.hypot(pl["endX"] - pl["startX"], pl["endY"] - pl["startY"]) * MM for pl in ls)
        key_nets[net] = {"pins": len(set(pins[net])), "layers": layers, "widths_mm": widths,
                         "line_count": len(ls), "arc_count": len(aa), "line_length_mm": round(length, 1),
                         "vias": via_nets.get(net, 0),
                         "pours": [p["name"] for p in pour_list if p["net"] == net]}
    analog = [n for n in ["IIN_N", "IIN_RAW", "IIN_SENSE", "IOUT_N", "IOUT_RAW", "IOUT_SENSE",
                           "VIN_DIV", "VIN_SENSE", "VOUT_DIV", "VOUT_SENSE", "NTC_RAW", "NTC_TAP", "REF_A", "REF_B"] if n in key_nets]
    analog_top_only = [n for n in analog if key_nets[n]["layers"] == [1] and key_nets[n]["vias"] == 0]

    api = json.loads((HERE / "probe-output.json").read_text(encoding="utf-8-sig"))["value"]
    pads_dump = json.loads((HERE / "pads-output.json").read_text(encoding="utf-8-sig"))["value"]
    pads = pads_dump["pads"]
    pad_nets = collections.Counter(p["net"] for p in pads if p["net"])

    def pad_box(p):
        sh = p.get("shape")
        if not sh or sh[0].upper() == "POLYGON":
            return None
        try:
            w, h = float(sh[1]) * MM, float(sh[2]) * MM
        except Exception:
            return None
        if round(p.get("rotation", 0)) % 180 == 90:
            w, h = h, w
        return (p["x"] - w / 2, p["y"] - h / 2, p["x"] + w / 2, p["y"] + h / 2)
    inside = []
    vias_raw = [pl for h, pl in vias]
    for v in vias_raw:
        x, y = v["centerX"] * MM, v["centerY"] * MM
        for p in pads:
            b = pad_box(p)
            if b and b[0] <= x <= b[2] and b[1] <= y <= b[3]:
                inside.append({"x": round(x, 3), "y": round(y, 3), "via_net": v["netName"],
                               "ref": p["ref"], "pad": p["n"], "pad_net": p["net"], "pad_layer": p["layer"]})
                break

    out = {
        "source": str(SRC), "sha256": hashlib.sha256(SRC.read_bytes()).hexdigest(),
        "api_readback_on_hash_identical_copy": {
            "eda_version": "lceda-pro 4.1.128",
            "counts": api["pcb"]["counts"], "drc_detailed": api["drc"], "drc_result": api["pcb"]["drcResult"],
            "rule_config_name": api["pcb"]["ruleName"], "differentialPairs": api["pcb"]["differentialPairs"],
            "usbLengthsMm": api["pcb"]["usbLengthsMm"], "stackup_total": api["pcb"]["stackup"]["totalThickness"],
            "stackup_unit": api["pcb"]["stackup"]["unit"],
        },
        "components": {"count": len(comps), "by_layer": dict(comp_layer), "bottom_refs": bottom, "locked": sorted(c["ref"] for c in comps if c["locked"])},
        "copper": {"lines_total": len(lines), "arcs_total": len(arcs), "vias_total": len(vias), "pours_total": len(pours),
                   "line_by_layer": line_by_layer, "arc_type_by_layer": arc_by_layer,
                   "arc_count_with_arcType_DOT": sum(1 for h, _ in arcs if h.get("arcType") == "DOT")},
        "arc_radius_by_track_width_mm": arc_radius,
        "long_diagonals_gt_3_5mm": long_diag,
        "via": {"nets": len(via_nets), "by_net": dict(via_nets.most_common()), "gnd_share": round(via_nets["GND"] / len(vias), 3),
                "centers_in_approx_smd_pad_boxes": len(inside), "unique_vias_in_pad": len({(x["x"], x["y"]) for x in inside}),
                "in_pad_net_mismatch": sum(1 for x in inside if x["via_net"] != x["pad_net"]),
                "in_pad_by_via_net": dict(collections.Counter(x["via_net"] for x in inside).most_common()),
                "in_pad_samples": inside[:20]},
        "pours": pour_list,
        "pad_net_dump": {"pads": len(pads), "pads_with_net": sum(1 for p in pads if p["net"]), "nets": len(pad_nets), "top_nets": dict(pad_nets.most_common(12))},
        "nets": {k: key_nets[k] for k in ["3V3", "3V3A", "3V3B", "GND", "I2C_SCL", "I2C_SDA", "PWR_IN", "A_HI", "A_LO", "B_HI", "B_LO",
                                             "VOUT_IN", "A_LO_OUT", "B_LO_OUT", "U6_SW", "FB", "BST", "VIN_RAW", "USB_D+", "USB_D-"] if k in key_nets},
        "analog_top_only_no_via": analog_top_only,
    }
    (HERE / "evidence.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"ok": True, "out": str(HERE / "evidence.json"), "components": len(comps), "pins": sum(key_nets[n]["pins"] for n in key_nets), "nets": len(key_nets)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
