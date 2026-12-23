#!/usr/bin/env python3
"""Read-only schematic-less overview render of Liangshan Pi PCB (not an EDA screenshot)."""
from __future__ import annotations
import json
import math
from pathlib import Path
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
SRC = Path(r"D:\666WorkSpace\LCEDA_WorkSpace\立创·梁山派开发板\pcb\PCB.epcb2")
ORIGIN_X, ORIGIN_Y = 80.0, 4.0
BOARD_W, BOARD_H = 46.0, 72.0
MM = 0.0254


def load():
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
    return recs


def arc_pts(pl, steps=14):
    sx, sy, ex, ey = (pl[k] * MM for k in ("startX", "startY", "endX", "endY"))
    theta = math.radians(pl["angle"])
    dx, dy = ex - sx, ey - sy
    c = math.hypot(dx, dy)
    if c < 1e-10 or abs(theta) < 1e-10:
        return [(sx, sy), (ex, ey)]
    r = c / (2 * abs(math.sin(theta / 2)))
    mx, my = (sx + ex) / 2, (sy + ey) / 2
    ux, uy = dx / c, dy / c
    h = r * math.cos(abs(theta) / 2) * (1 if theta > 0 else -1)
    cx, cy = mx - uy * h, my + ux * h
    a0 = math.atan2(sy - cy, sx - cx)
    return [(cx + r * math.cos(a0 + theta * j / steps), cy + r * math.sin(a0 + theta * j / steps)) for j in range(steps + 1)]


def render(recs, pads, layers, out, scale=16, include_pads=True):
    W, H = int(BOARD_W * scale), int(BOARD_H * scale)
    img = Image.new("RGBA", (W, H), "#15181d")
    colors = {1: (255, 92, 84), 2: (88, 150, 255)}
    def P(x, y):
        return ((x - ORIGIN_X) * scale, (ORIGIN_Y + BOARD_H - (y)) * scale)
    # Actual board copper runs.
    tr = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(tr)
    for h, pl in recs:
        if h.get("type") == "LINE" and pl.get("layerId") in layers:
            col = colors[pl["layerId"]]
            wpx = max(1, round(pl["width"] * MM * scale))
            d.line([P(pl["startX"] * MM, pl["startY"] * MM), P(pl["endX"] * MM, pl["endY"] * MM)], fill=col + (225,), width=wpx)
    for h, pl in recs:
        if h.get("type") == "ARC" and pl.get("layerId") in layers:
            col = colors[pl["layerId"]]
            wpx = max(1, round(pl["width"] * MM * scale))
            d.line([P(x, y) for x, y in arc_pts(pl)], fill=col + (225,), width=wpx)
    # Real teardrops are copper fill, lightly shown.
    for h, pl in recs:
        if h.get("type") == "TEARDROP" and pl.get("layerId") in layers:
            path = pl.get("path") or []
            pts = []
            for token in path:
                if isinstance(token, (int, float)):
                    pts.append(token)
            if len(pts) >= 6 and len(pts) % 2 == 0:
                xy = [P(pts[i] * MM, pts[i + 1] * MM) for i in range(0, len(pts), 2)]
                if len(xy) >= 3:
                    d.polygon(xy, fill=colors[pl["layerId"]] + (70,))
    img.alpha_composite(tr)
    if include_pads:
        pa = Image.new("RGBA", (W, H), (0, 0, 0, 0)); pd = ImageDraw.Draw(pa)
        for p in pads:
            sh = p.get("shape")
            if not sh or sh[0].upper() == "POLYGON":
                continue
            if p.get("layer") == 1:
                if 1 not in layers: continue
                col = (250, 205, 125)
            elif p.get("layer") == 2:
                if 2 not in layers: continue
                col = (135, 185, 255)
            elif p.get("layer") == 12:
                col = (235, 220, 160)
            else:
                continue
            try:
                w, hh = float(sh[1]) * MM, float(sh[2]) * MM
            except Exception:
                continue
            if round(p.get("rotation", 0)) % 180 == 90:
                w, hh = hh, w
            a, b = P(p["x"] - w / 2, p["y"] + hh / 2), P(p["x"] + w / 2, p["y"] - hh / 2)
            box = (min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1]))
            pd.rectangle(box, fill=col + (135,), outline=col + (230,), width=1)
        img.alpha_composite(pa)
    vd = ImageDraw.Draw(img)
    for h, pl in recs:
        if h.get("type") != "VIA":
            continue
        x, y = pl["centerX"] * MM, pl["centerY"] * MM
        r = pl["viaDiameter"] * MM / 2 * scale
        px, py = P(x, y)
        vd.ellipse((px - r, py - r, px + r, py + r), fill=(235, 235, 225, 255))
        hr = pl["holeDiameter"] * MM / 2 * scale
        vd.ellipse((px - hr, py - hr, px + hr, py + hr), fill=(22, 22, 22, 255))
    gd = ImageDraw.Draw(img)
    gd.rounded_rectangle((P(84.2, 74.0), P(125.1, 5.55)), radius=int(150 * MM * scale), outline=(130, 140, 150, 255), width=2)
    img.convert("RGB").save(out)
    print("wrote", out)


def main():
    out = HERE / "renders"; out.mkdir(exist_ok=True)
    recs = load(); pads = json.loads((HERE / "pads-output.json").read_text(encoding="utf-8-sig"))["value"]["pads"]
    render(recs, pads, {1}, out / "L1_top_pads.png")
    render(recs, pads, {2}, out / "L4_bottom_pads.png")
    render(recs, pads, {1, 2}, out / "all_signal_pads.png")
    render(recs, pads, {1, 2}, out / "all_signal_no_pads.png", include_pads=False)


if __name__ == "__main__":
    main()
