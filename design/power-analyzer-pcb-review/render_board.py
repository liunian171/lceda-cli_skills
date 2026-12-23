#!/usr/bin/env python3
"""Read-only visual reconstruction of the portable power-quality-analyzer PCB.

The rendering is for orientation/review only; it is not an EDA screenshot.
Input is the original .epcb2 (not modified). Coordinates are normalized to mm.
"""
from __future__ import annotations
import argparse
import json
import math
from collections import defaultdict
from pathlib import Path
from PIL import Image, ImageDraw

SRC = Path(r"D:\666WorkSpace\LCEDA_WorkSpace\便携电源质量分析仪\pcb\PCB1.epcb2")
BOARD_W, BOARD_H = 100.0, 90.0


def load_records():
    recs, active = [], False
    with SRC.open(encoding="utf-8") as f:
        for i, line in enumerate(f):
            s = line.strip()
            if not s:
                continue
            a, _, b = s.partition("||")
            try:
                h = json.loads(a)
                pl = json.loads(b.rstrip("|")) if b.rstrip("|") else {}
            except Exception:
                continue
            if h.get("type") == "DOCHEAD":
                active = pl.get("docType") == "PCB"
            if active:
                recs.append((i + 1, h, pl))
    return recs


def parse_fill(path):
    """Parse POURED fill path (source units: 10 mil) into mm points."""
    pts, i, n = [], 0, len(path)
    def push(x, y):
        pts.append((x * 0.254, y * 0.254))
    if n >= 2 and isinstance(path[0], (int, float)) and isinstance(path[1], (int, float)):
        push(path[0], path[1]); i = 2
    while i < n:
        cmd = path[i]
        if cmd == "L":
            i += 1
            while i + 1 < n and not isinstance(path[i], str):
                push(path[i], path[i + 1]); i += 2
        elif cmd == "ARC":
            # angle, end x, end y -> chord approximation for overview only
            if i + 3 < n:
                push(path[i + 2], path[i + 3])
            i += 4
        else:
            i += 1
    return pts


def arc_points(pl, steps=16):
    """Sample an EDA raw ARC (mil coordinates, y up) as mm points."""
    sx, sy, ex, ey = (pl[k] * 0.0254 for k in ("startX", "startY", "endX", "endY"))
    theta = math.radians(pl["angle"])
    chord = (ex - sx, ey - sy)
    c = math.hypot(*chord)
    if c < 1e-9 or abs(theta) < 1e-9:
        return [(sx, sy), (ex, ey)]
    r = c / (2 * abs(math.sin(theta / 2)))
    mx, my = (sx + ex) / 2, (sy + ey) / 2
    ux, uy = chord[0] / c, chord[1] / c
    left = (-uy, ux)  # y-up
    h = r * math.cos(abs(theta) / 2) * (1 if theta > 0 else -1)
    cx, cy = mx + left[0] * h, my + left[1] * h
    a0 = math.atan2(sy - cy, sx - cx)
    pts = []
    for j in range(steps + 1):
        a = a0 + theta * j / steps
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def render(recs, layer_set, out_path, scale=12, alpha=230, pads=None):
    W, H = int(BOARD_W * scale), int(BOARD_H * scale)
    img = Image.new("RGBA", (W, H), "#16181d")
    # Subtle board area.
    bg = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d0 = ImageDraw.Draw(bg)
    d0.rounded_rectangle((0, 0, W - 1, int(89.95 * scale)), radius=int(3 * scale), fill=(28, 31, 38, 255))
    img.alpha_composite(bg)
    colors = {1: (255, 86, 80), 2: (80, 145, 255), 16: (70, 210, 125), 15: (210, 170, 80)}
    def P(x, y):
        return (x * scale, (BOARD_H - y) * scale)
    # Filled pours first.
    for ln, h, pl in recs:
        if h["type"] != "POURED" or not pl.get("pourFill"):
            continue
        # map by matching id against POUR layer/net
        pid = json.loads(h["id"])[1]
        meta = pour_meta.get(pid)
        if not meta:
            continue
        lay = meta["layerId"]
        if lay not in layer_set:
            continue
        col = colors.get(lay, (150, 150, 150))
        for f in pl["pourFill"]:
            pts = parse_fill(f["path"])
            if len(pts) >= 3:
                overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                ImageDraw.Draw(overlay).polygon([P(x, y) for x, y in pts], fill=col + (38,))
                img.alpha_composite(overlay)
    # Actual pad boxes from a read-only EDA dump (optional).
    if pads:
        pad_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        pd = ImageDraw.Draw(pad_layer)
        for p in pads:
            sh = p.get("shape")
            if not sh:
                continue
            typ = str(sh[0]).upper()
            try:
                # In this project's getAllPinsByPrimitiveId() payload, RECT and most
                # OVAL/ELLIPSE dimensions are in mil (checked against 0603 and SOIC-8).
                w, h = float(sh[1] or 0) * 0.0254, float(sh[2] or 0) * 0.0254
            except (TypeError, ValueError):
                continue
            if round(p.get("rotation", 0)) % 180 == 90:
                w, h = h, w
            layer = p.get("layer")
            if layer == 1:
                if 1 not in layer_set: continue
                col = (255, 200, 120)
            elif layer == 2:
                if 2 not in layer_set: continue
                col = (130, 180, 255)
            elif layer == 12:
                col = (240, 225, 160)
            else:
                continue
            x, y = p["x"], p["y"]
            a_pt, b_pt = P(x - w / 2, y + h / 2), P(x + w / 2, y - h / 2)
            pd.rectangle([min(a_pt[0], b_pt[0]), min(a_pt[1], b_pt[1]),
                          max(a_pt[0], b_pt[0]), max(a_pt[1], b_pt[1])],
                         fill=col + (110,), outline=col + (235,), width=1)
        img.alpha_composite(pad_layer)
    # Tracks.
    track = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    td = ImageDraw.Draw(track)
    for ln, h, pl in recs:
        if h["type"] != "LINE":
            continue
        lay = pl["layerId"]
        if lay not in layer_set:
            continue
        col = colors.get(lay, (200, 200, 200))
        wpx = max(1, int(round(pl["width"] * 0.0254 * scale)))
        td.line([P(pl["startX"] * 0.0254, pl["startY"] * 0.0254),
                 P(pl["endX"] * 0.0254, pl["endY"] * 0.0254)], fill=col + (alpha,), width=wpx)
    for ln, h, pl in recs:
        if h["type"] != "ARC":
            continue
        lay = pl["layerId"]
        if lay not in layer_set:
            continue
        col = colors.get(lay, (200, 200, 200))
        wpx = max(1, int(round(pl["width"] * 0.0254 * scale)))
        pts = arc_points(pl)
        td.line([P(x, y) for x, y in pts], fill=col + (alpha,), width=wpx)
    img.alpha_composite(track)
    # Vias last.
    vd = ImageDraw.Draw(img)
    for ln, h, pl in recs:
        if h["type"] != "VIA":
            continue
        x, y = pl["centerX"] * 0.0254, pl["centerY"] * 0.0254
        r = pl["viaDiameter"] * 0.0254 / 2 * scale
        px, py = P(x, y)
        vd.ellipse((px - r, py - r, px + r, py + r), fill=(230, 230, 220, 255))
        hr = pl["holeDiameter"] * 0.0254 / 2 * scale
        vd.ellipse((px - hr, py - hr, px + hr, py + hr), fill=(20, 20, 20, 255))
    # Reference grid every 10mm and board edge.
    gd = ImageDraw.Draw(img)
    gd.rounded_rectangle((0, 0, W - 1, int(89.95 * scale)), radius=int(3 * scale), outline=(120, 130, 140, 255), width=2)
    for x in range(10, 100, 10):
        gd.line([P(x, 0), P(x, 0.8)], fill=(160, 160, 160, 255), width=1)
    img.convert("RGB").save(out_path)
    print("wrote", out_path)


def main():
    global pour_meta
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default=str(Path(__file__).resolve().parent / "renders"))
    ap.add_argument("--scale", type=int, default=12)
    ap.add_argument("--pads", default=None)
    a = ap.parse_args()
    out = Path(a.out_dir); out.mkdir(parents=True, exist_ok=True)
    recs = load_records()
    pour_meta = {h["id"]: pl for _, h, pl in recs if h["type"] == "POUR"}
    pads_path = Path(a.pads) if a.pads else Path(__file__).resolve().parent / "pads-output.json"
    pads = None
    if pads_path.exists():
        pads = json.loads(pads_path.read_text(encoding="utf-8-sig")).get("value", {}).get("pads", [])
    tag = "_pads" if pads else ""
    render(recs, {1}, out / f"L1_top{tag}.png", a.scale, pads=pads)
    render(recs, {2}, out / f"L4_bottom{tag}.png", a.scale, pads=pads)
    render(recs, {16}, out / f"L3_inner2{tag}.png", a.scale, pads=pads)
    render(recs, {15}, out / f"L2_inner1_gnd{tag}.png", a.scale, pads=pads)
    render(recs, {1, 2, 16}, out / f"all_copper{tag}.png", a.scale, pads=pads)


if __name__ == "__main__":
    main()
