#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""源记录审计：分区框（SCH-BX）与导线样式（SCH-WR-STYLE）。

输入是嘉立创EDA `sys_FileManager.getDocumentSource('active')` 的原文导出（也可传入
`lceda-pro invoke` 的 JSON 信封，脚本会自动取 `value`）。每行格式：

    {"type":"RECT","ticket":12,"id":"..."}||{...payload...}|

为什么需要这条通道：`schematic-brief` 只给坐标，不给 RECT 图元、也不给导线样式，
所以 SCH-BX（分区框存在性/样式/越界/间距）与 SCH-WR-STYLE（线色线宽）无法从 brief 判定。

坐标系：源记录的 y 与 `schematic-brief` 相位相反（源 y = -brief y，实测 P3 J_IDC.1
brief (470,455) vs 源 LINE (470,-455)）。本脚本只在源坐标内自洽比较，不跨通道混用。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

OUT_SCHEMA = "lceda-sch-source-audit/v1"
REC_RE = re.compile(r"^(\{[^\n]*?\})\|\|(.*)$")

RECT_MIN, RECT_MAX = 2, 4
RECT_GAP_MIN = 15
# 真实样本校准（evidence/rect-sample.json，2026-12-26）：源记录用 null 表示"走默认"，
# 所以 strokeWidth/fillColor 的合格判据是「null 或等于规范值」，不能要求字面量。
RECT_STYLE = {"strokeColor": "#4A7EBB", "strokeStyle": "SHORT_DASH"}
RECT_STYLE_DEFAULTABLE = {"strokeWidth": 1, "fillColor": None}
RECT_RADIUS = 6
# 图框在源坐标里的范围：实测器件 x∈[0,1000] y∈[-715,0]、导线 y∈[-750,-200]，
# 而图框为 1170×825 且源 y 向下为负 → x∈[0,1170]、y∈[-825,0]。
FRAME_W, FRAME_H = 1170, 825
FRAME_BOX = (0.0, -float(FRAME_H), float(FRAME_W), 0.0)


def load_source(path):
    """读取导出文本；支持裸文本与 {"ok":true,"value":"<文本>"} 两种形态。"""
    raw = Path(path).read_text(encoding="utf-8-sig", errors="ignore")
    stripped = raw.lstrip()
    if stripped.startswith("{"):
        try:
            doc = json.loads(raw)
        except json.JSONDecodeError:
            doc = None
        if isinstance(doc, dict):
            for key in ("value", "text", "source"):
                if isinstance(doc.get(key), str):
                    return doc[key]
            if isinstance(doc.get("value"), dict):
                for key in ("text", "source", "content"):
                    if isinstance(doc["value"].get(key), str):
                        return doc["value"][key]
    return raw


def parse_records(text):
    """把源文本拆成 {type: [payload, ...]}。坏行跳过并计数。"""
    out, bad = {}, 0
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        m = REC_RE.match(line)
        if not m:
            bad += 1
            continue
        try:
            head = json.loads(m.group(1))
        except json.JSONDecodeError:
            bad += 1
            continue
        payload_raw = m.group(2).strip().rstrip("|")
        payload = {}
        if payload_raw.startswith("{"):
            try:
                payload = json.loads(payload_raw)
            except json.JSONDecodeError:
                payload = {}
        out.setdefault(str(head.get("type")), []).append({"id": head.get("id"), **payload})
    return out, bad


def build_refs(attrs):
    """ATTR(parentId, key=Designator) → {compId: 位号}。"""
    refs = {}
    for a in attrs:
        if str(a.get("key")) == "Designator":
            pid = a.get("parentId")
            val = a.get("value")
            if pid and isinstance(val, str) and val and not val.startswith("="):
                refs[pid] = val
    return refs


def rect_box(r):
    """RECT → (x1,y1,x2,y2)。

    真实字段名是 dotX1/dotX2/dotY1/dotY2（evidence/rect-sample.json 实测）；
    另保留 x/y/w/h 与 startX/endX 两种写法以兼容其他版本。
    """
    if all(k in r for k in ("dotX1", "dotY1", "dotX2", "dotY2")):
        return (min(r["dotX1"], r["dotX2"]), min(r["dotY1"], r["dotY2"]),
                max(r["dotX1"], r["dotX2"]), max(r["dotY1"], r["dotY2"]))
    if all(k in r for k in ("x", "y", "w", "h")):
        x, y, w, h = r["x"], r["y"], r["w"], r["h"]
        return min(x, x + w), min(y, y + h), max(x, x + w), max(y, y + h)
    if all(k in r for k in ("startX", "startY", "endX", "endY")):
        return (min(r["startX"], r["endX"]), min(r["startY"], r["endY"]),
                max(r["startX"], r["endX"]), max(r["startY"], r["endY"]))
    return None


def inside(px, py, box):
    return box[0] <= px <= box[2] and box[1] <= py <= box[3]


def audit(text):
    recs, bad = parse_records(text)
    comps = recs.get("COMPONENT") or []
    rects = recs.get("RECT") or []
    lines = recs.get("LINE") or []
    refs = build_refs(recs.get("ATTR") or [])

    violations, unverifiable = [], []

    def add(rule, severity, msg, items=None):
        violations.append({"rule": rule, "severity": severity, "message": msg,
                           "count": len(items) if items else 1, "items": (items or [])[:12]})

    # ---------- SCH-BX-01 分区框数量 ----------
    if not rects:
        add("SCH-BX-01", "error",
            f"本页 0 个分区框（RECT=0；规范要求每页 {RECT_MIN}–{RECT_MAX} 个）")
    elif len(rects) < RECT_MIN:
        add("SCH-BX-01", "error",
            f"分区框只有 {len(rects)} 个，少于下限 {RECT_MIN}（分区未做完）")
    elif len(rects) > RECT_MAX:
        add("SCH-BX-01", "warn", f"分区框 {len(rects)} 个 > 上限 {RECT_MAX}")

    # ---------- SCH-BX-02 分区框样式（null = 默认值，按默认值判合格） ----------
    bad_style = []
    for r in rects:
        rid = r.get("id")
        for k, want in RECT_STYLE.items():
            if k in r and r[k] != want:
                bad_style.append(f"{rid}: {k}={r[k]!r} != {want!r}")
        for k, want in RECT_STYLE_DEFAULTABLE.items():
            if k in r and r[k] not in (None, want):
                bad_style.append(f"{rid}: {k}={r[k]!r} != {want!r} 或 null")
        for k in ("radiusX", "radiusY"):
            if k in r and r[k] != RECT_RADIUS:
                bad_style.append(f"{rid}: {k}={r[k]} != {RECT_RADIUS}")
    if bad_style:
        add("SCH-BX-02", "warn", "分区框样式与规范不一致", bad_style)

    # ---------- SCH-BX-05 分区框必须落在图框内 ----------
    boxes_all = [(r.get("id"), rect_box(r)) for r in rects]
    outside_frame = []
    for rid, b in boxes_all:
        if not b:
            continue
        parts = []
        if b[0] < FRAME_BOX[0]:
            parts.append(f"左越界 {FRAME_BOX[0] - b[0]:.0f}")
        if b[2] > FRAME_BOX[2]:
            parts.append(f"右越界 {b[2] - FRAME_BOX[2]:.0f}")
        if b[3] > FRAME_BOX[3]:
            parts.append(f"上越界 {b[3] - FRAME_BOX[3]:.0f}")
        if b[1] < FRAME_BOX[1]:
            parts.append(f"下越界 {FRAME_BOX[1] - b[1]:.0f}")
        if parts:
            outside_frame.append(f"{rid} box=({b[0]:.0f},{b[1]:.0f})-({b[2]:.0f},{b[3]:.0f}) " + "，".join(parts))
    if outside_frame:
        add("SCH-BX-05", "error",
            f"分区框超出图框（源坐标 x∈[0,{FRAME_W}] y∈[-{FRAME_H},0]）", outside_frame)

    # ---------- SCH-BX-03 器件落在框外 ----------
    # 只有在"确实做了分区"（>= RECT_MIN）时才判，否则会把「随手画的单个框」
    # 误当成分区边界，一次性报出几十条 outside，掩盖真正的根因（BX-01）。
    boxes = [b for b in (rect_box(r) for r in rects) if b]
    if len(boxes) >= RECT_MIN:
        outside = []
        for c in comps:
            x, y = c.get("x"), c.get("y")
            if x is None or y is None:
                continue
            if not any(inside(x, y, b) for b in boxes):
                tag = refs.get(c.get("id")) or c.get("id")
                outside.append(f"{tag}@({x},{y})")
        if outside:
            add("SCH-BX-03", "error", "器件不在任何分区框内", outside)

    # ---------- SCH-BX-04 框间距 ----------
    if len(boxes) >= RECT_MIN:
        tight = []
        for i in range(len(boxes)):
            for j in range(i + 1, len(boxes)):
                a, b = boxes[i], boxes[j]
                dx = max(0, max(a[0], b[0]) - min(a[2], b[2]))
                dy = max(0, max(a[1], b[1]) - min(a[3], b[3]))
                gap = max(dx, dy)
                if gap < RECT_GAP_MIN:
                    tight.append(f"框{i} 与 框{j} 间距 {gap} < {RECT_GAP_MIN}")
        if tight:
            add("SCH-BX-04", "warn", "分区框间距过小", tight)

    # ---------- SCH-WR-STYLE-01 导线样式 ----------
    styled = [ln for ln in lines
              if ln.get("strokeColor") or ln.get("strokeWidth") or ln.get("strokeStyle")]
    if styled:
        sample = [f"{ln.get('id')}: color={ln.get('strokeColor')} width={ln.get('strokeWidth')}"
                  for ln in styled[:6]]
        add("SCH-WR-STYLE-01", "info",
            f"存在 {len(styled)} 条非默认样式导线（ref 建议电源线 #D90000/宽2，本项目尚未定为硬规则）",
            sample)
    unverifiable.append({
        "rule": "SCH-WR-STYLE-01(电源归属)",
        "reason": "源记录 WIRE 只含 zIndex/locked，不含网络名，无法把 LINE 归到电源网",
        "howToCheck": "需与 brief 的 netMap 或 WIRE↔LINE lineGroup 映射联合判定",
    })

    errors = [v for v in violations if v["severity"] == "error"]
    return {
        "schema": OUT_SCHEMA,
        "ok": not errors,
        "counts": {
            "records": {k: len(v) for k, v in sorted(recs.items())},
            "badLines": bad,
            "components": len(comps),
            "rects": len(rects),
            "lines": len(lines),
            "styledLines": len(styled),
        },
        "violations": violations,
        "unverifiable": unverifiable,
        "meta": {
            "rectMin": RECT_MIN, "rectMax": RECT_MAX, "rectGapMin": RECT_GAP_MIN,
            "rectStyle": RECT_STYLE, "rectStyleDefaultable": RECT_STYLE_DEFAULTABLE,
            "rectRadius": RECT_RADIUS,
            "rectFields": "dotX1/dotX2/dotY1/dotY2（真实样本校准）",
            "coordinateNote": "源记录 y = -brief y；本脚本只在源坐标内比较",
            "limits": ["null 表示走默认值，故 strokeWidth/fillColor 按「null 或等于规范值」判合格",
                       "LINE 无法归到网络（WIRE 记录不含网络名）"],
        },
    }


def summarize(res):
    c = res["counts"]
    print(f"records: {c['records']}  badLines={c['badLines']}")
    print(f"components={c['components']} rects={c['rects']} lines={c['lines']} styledLines={c['styledLines']}")
    print("-" * 70)
    if res["violations"]:
        for v in res["violations"]:
            print(f"* {v['rule']} [{v['severity']}] x{v['count']}: {v['message']}")
            for it in v["items"]:
                print(f"    {it}")
    else:
        print("违规: 无")
    print("-" * 70)
    print("无法机检:")
    for u in res["unverifiable"]:
        print(f"  {u['rule']}: {u['reason']}\n      → {u['howToCheck']}")


def main(argv=None):
    ap = argparse.ArgumentParser(description="源记录审计：分区框 + 导线样式（离线）")
    ap.add_argument("--source", nargs="+", required=True, help="getDocumentSource 导出文本（可多个）")
    ap.add_argument("--out", default=None)
    ap.add_argument("--strict", action="store_true", help="warn 也当失败")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args(argv)

    results = []
    for p in a.source:
        try:
            text = load_source(p)
        except OSError as exc:
            print(json.dumps({"schema": OUT_SCHEMA, "ok": False,
                              "errors": [{"code": "SOURCE_UNREADABLE", "msg": str(exc)}]}, ensure_ascii=False))
            return 2
        res = audit(text)
        res["source"] = p
        results.append(res)
        if not a.quiet:
            print(f"== {p}")
            summarize(res)

    payload = results[0] if len(results) == 1 else {"schema": OUT_SCHEMA, "results": results}
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        if not a.quiet:
            print("JSON 已写出:", a.out)

    bad = [v for r in results for v in r["violations"]
           if v["severity"] == "error" or (a.strict and v["severity"] == "warn")]
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
