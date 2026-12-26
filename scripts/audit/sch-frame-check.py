#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Schematic frame / safe-area / title-block audit (offline, read-only).

输入 `schematic-brief.js --args '{"detail":true}'` 的输出（`value.schema = schematic-brief/v1`），
只读判定图框存在与原点、内容安全区、标题栏禁布区、页命名格式、页密度。

与 `schematic-page-rules-audit.py` 的分工：本脚本覆盖"页级/框级"几何，
不重复后者已有的栅格/线段/电容极性/旗标折返等器件级规则。

规则编号沿用外部 ref（lceda-layout-skill 的 SCH-SH-* / SCH-BX-*），正文已中文重写；
图框尺寸用本项目实测 1170x825（evidence/audit-L225-page-frame-probe.json 的 tb.Width/Height），
不用 ref 文档里的 1169x827。

两条实现纪律（由 H750 驱动板实测得出，见 docs/log.md L-232）：
  1. 几何判定只取可见图元。隐藏属性标签 (visible=false) 会成批产生假阳性——初版未过滤时
     SCH-SH-03 在 P2 页报 3 条，其中 2 条是假阳性（误报率 67%）。
  2. 禁布区必须同时判"点落入"和"线段穿越"。只判端点会漏掉两端都在区外、中段横穿标题栏的导线。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

OUT_SCHEMA = "lceda-sch-frame-check/v1"
BRIEF_SCHEMA = "schematic-brief/v1"

FRAME_W, FRAME_H = 1170, 825
FRAME_BOX = {"x": (0, FRAME_W), "y": (0, FRAME_H)}
# 建议留白（ref 数值）：只做 warn。实测 UNO R3 的页标题文字在 x=28~30 / y=795，
# 属正常排版；按 ref 原值判 error 会一次产生 22 条假阳性。
SAFE_X = (35, 1140)
SAFE_Y = (20, 785)
TB_X = (460, 1160)
TB_Y = (10, 190)
DENSITY_MAX = 50
PAGE_NAME_RE = re.compile(r"^\d+_[A-Z0-9_]+$")

RULES = {
    "SCH-SH-01": {"severity": "error", "title": "图框存在且位于原点、无旋转", "waiver": "none"},
    "SCH-SH-02": {"severity": "error", "title": "内容不得超出图框 x∈[0,1170] y∈[0,825]", "waiver": "none"},
    "SCH-SH-03": {"severity": "error", "title": "内容不得进入标题栏禁布区（标题栏隐藏时整条跳过）",
                  "waiver": "ai_allowed_with_evidence"},
    "SCH-SH-04": {"severity": "warn", "title": "页名格式 <序号>_<大写功能缩写>", "waiver": "user_required"},
    "SCH-SH-05": {"severity": "info", "title": "页密度（0 器件=空页，>50 建议拆页）", "waiver": "warn_only"},
    "SCH-SH-06": {"severity": "warn", "title": "标题栏可见性（隐藏需确认是否有意）", "waiver": "user_required"},
    "SCH-SH-07": {"severity": "warn", "title": "内容应留出建议边距 x∈[35,1140] y∈[20,785]", "waiver": "warn_only"},
}

UNVERIFIABLE_REASON = {
    "SCH-BX-01/05": {
        "reason": "brief 的 frames[] 为空且不含 RECT 分区框图元，无法判定分区框存在/越界/留白",
        "howToCheck": "getDocumentSource('active') 取源 RECT 记录，或 renderRegion 目检",
    },
    "SCH-SH-01(规格)": {
        "reason": "brief 不含 tb.Size / Page Size / Border / Device，无法判定是否为 A4 图框",
        "howToCheck": "活 API probe tb 字段（参见 evidence/audit-L225-page-frame-probe.json）",
    },
}


def load_brief(path):
    """读取 brief；兼容 `{ok,value}` 包装与裸 value 两种形态。"""
    raw = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    val = raw.get("value", raw) if isinstance(raw, dict) else raw
    if not isinstance(val, dict) or val.get("schema") != BRIEF_SCHEMA:
        raise ValueError(f"{path}: 期望 schema={BRIEF_SCHEMA}，实际 {val.get('schema') if isinstance(val, dict) else type(val)}")
    return val


def in_rect(x, y, rx, ry):
    return rx[0] <= x <= rx[1] and ry[0] <= y <= ry[1]


def seg_hits_rect(x1, y1, x2, y2, rx, ry):
    """Liang-Barsky：线段与矩形是否有交集（含两端都在矩形外但中段穿越）。"""
    dx, dy = x2 - x1, y2 - y1
    p = (-dx, dx, -dy, dy)
    q = (x1 - rx[0], rx[1] - x1, y1 - ry[0], ry[1] - y1)
    u1, u2 = 0.0, 1.0
    for pi, qi in zip(p, q):
        if pi == 0:
            if qi < 0:
                return False
        else:
            t = qi / pi
            if pi < 0:
                if t > u2:
                    return False
                u1 = max(u1, t)
            else:
                if t < u1:
                    return False
                u2 = min(u2, t)
    return True


def page_points(pg):
    """页内所有可见图元的坐标点 [(kind, label, x, y)]。隐藏标签/文本一律排除。"""
    pts = []
    for c in pg.get("components") or []:
        ref = c.get("ref") or c.get("name")
        if c.get("x") is not None and c.get("y") is not None:
            pts.append(("component", ref, c.get("x"), c.get("y")))
        for p in c.get("pins") or []:
            if p.get("x") is not None and p.get("y") is not None:
                pts.append(("pin", f"{ref}.{p.get('n')}", p.get("x"), p.get("y")))
    for f in pg.get("netflags") or []:
        if f.get("x") is not None and f.get("y") is not None:
            pts.append(("netflag", f.get("net"), f.get("x"), f.get("y")))
    for g in pg.get("wireGroups") or []:
        for seg in g.get("segments") or []:
            if len(seg) >= 4:
                pts.append(("wire", g.get("net"), seg[0], seg[1]))
                pts.append(("wire", g.get("net"), seg[2], seg[3]))
    for lb in pg.get("labels") or []:
        if lb.get("x") is None or lb.get("visible") is False:
            continue
        pts.append(("label", lb.get("text") or lb.get("key"), lb.get("x"), lb.get("y")))
    for tx in pg.get("texts") or []:
        # texts 用 content 字段（实测），label 才用 text；两者都要兼容
        if tx.get("x") is None or tx.get("visible") is False:
            continue
        pts.append(("text", tx.get("content") or tx.get("text"), tx.get("x"), tx.get("y")))
    return pts


def check_page(pg):
    """单页检查，返回 (violations, info)。"""
    tag = pg.get("tag")
    name = pg.get("name")
    counts = pg.get("counts") or {}
    sheets = [r for r in (pg.get("rawComponents") or []) if r.get("componentType") == "sheet"]
    pts = page_points(pg)
    xs = [p[2] for p in pts]
    ys = [p[3] for p in pts]

    info = {
        "tag": tag,
        "name": name,
        "showTitleBlock": pg.get("showTitleBlock"),
        "sheetComponents": len(sheets),
        "realComponents": counts.get("realComponents"),
        "netflags": counts.get("netflags"),
        "wireGroups": counts.get("wireGroups"),
        "visiblePoints": len(pts),
        "bbox": [min(xs), min(ys), max(xs), max(ys)] if xs else None,
    }

    out = []

    def add(rule, message, items=None, severity=None):
        out.append({
            "rule": rule,
            "severity": severity or RULES[rule]["severity"],
            "page": tag,
            "pageName": name,
            "message": message,
            "count": len(items) if items else 1,
            "items": (items or [])[:12],
        })

    if not sheets:
        add("SCH-SH-01", "页面无 sheet(图框) 组件")
    for s in sheets:
        if (s.get("x"), s.get("y")) != (0, 0) or (s.get("rot") or 0) != 0:
            add("SCH-SH-01", f"图框不在原点或有旋转: x={s.get('x')} y={s.get('y')} rot={s.get('rot')}")

    if pg.get("showTitleBlock") is False:
        add("SCH-SH-06", "showTitleBlock=False（标题栏隐藏，需确认是否有意）")

    # SCH-SH-02 出图框（硬错）
    outside = [f"{k}:{i}@({x},{y})" for k, i, x, y in pts
               if not (FRAME_BOX["x"][0] <= x <= FRAME_BOX["x"][1]
                       and FRAME_BOX["y"][0] <= y <= FRAME_BOX["y"][1])]
    if outside:
        add("SCH-SH-02", "可见图元超出图框 x∈[0,1170] y∈[0,825]", outside)

    # SCH-SH-07 建议留白不足（warn；ref 数值，非硬底线）
    tight = [f"{k}:{i}@({x},{y})" for k, i, x, y in pts
             if not (SAFE_X[0] <= x <= SAFE_X[1] and SAFE_Y[0] <= y <= SAFE_Y[1])
             and f"{k}:{i}@({x},{y})" not in outside]
    if tight:
        add("SCH-SH-07", "可见图元未留出建议边距 x∈[35,1140] y∈[20,785]", tight)

    # SCH-SH-03 标题栏禁布区：标题栏隐藏时该区域是自由空间，整条跳过（用户 2026-12-26 确认）
    if pg.get("showTitleBlock") is not False:
        hits = [f"{k}:{i}@({x},{y})" for k, i, x, y in pts if in_rect(x, y, TB_X, TB_Y)]
        for g in pg.get("wireGroups") or []:
            for seg in g.get("segments") or []:
                if len(seg) >= 4 and seg_hits_rect(seg[0], seg[1], seg[2], seg[3], TB_X, TB_Y):
                    hits.append(f"seg:{g.get('net')}({seg[0]},{seg[1]})->({seg[2]},{seg[3]})")
        if hits:
            add("SCH-SH-03", "内容进入标题栏禁布区 x∈[460,1160] y∈[10,190]", hits)

    if not PAGE_NAME_RE.match(str(name or "")):
        add("SCH-SH-04", f"页名 '{name}' 不符合 <序号>_<大写功能缩写>（如 2_PWR）")

    rc = counts.get("realComponents")
    if rc == 0:
        add("SCH-SH-05", "本页 0 个实际器件（空页/仅图框）", severity="info")
    elif isinstance(rc, int) and rc > DENSITY_MAX:
        add("SCH-SH-05", f"器件数 {rc} > {DENSITY_MAX}，建议拆页", severity="warn")

    return out, info


def check_brief(path):
    val = load_brief(path)
    pages = val.get("pages") or []
    violations, infos = [], []
    for pg in pages:
        v, i = check_page(pg)
        violations += v
        infos.append(i)
    return {
        "schema": OUT_SCHEMA,
        "ok": not any(v["severity"] == "error" for v in violations),
        "source": str(path),
        "generatedAt": val.get("generatedAt"),
        "project": (val.get("project") or {}).get("friendlyName"),
        "pageOrder": [(p.get("tag"), p.get("name")) for p in (val.get("pageOrder") or [])],
        "pages": infos,
        "violations": violations,
        "unverifiable": [{"rule": k, "reason": v["reason"], "howToCheck": v["howToCheck"]}
                         for k, v in UNVERIFIABLE_REASON.items()],
        "meta": {
            "frame": {"w": FRAME_W, "h": FRAME_H, "measured": True},
            "frameBox": FRAME_BOX,
            "safeArea": {"x": SAFE_X, "y": SAFE_Y, "role": "建议留白，仅 warn"},
            "titleBlockZone": {"x": TB_X, "y": TB_Y,
                               "applies_only_when": "showTitleBlock != false（隐藏时该区域自由）"},
            "rules": RULES,
            "note": "counts.nets / pinConnections / drc 是工程级字段，不可当页级指标使用",
            "limits": ["只用点坐标，未计符号包络", "框内留白、分区框、线色线宽不在本脚本范围",
                       "texts 使用 content 字段，labels 使用 text 字段"],
        },
    }


def summarize(res):
    print(f"brief      : {res['source']}")
    print(f"project    : {res['project']}  generatedAt: {res['generatedAt']}")
    print(f"pageOrder  : {res['pageOrder']}")
    print("-" * 78)
    for pg in res["pages"]:
        print(f"[{pg['tag']}] {pg['name']}  titleBlock={pg['showTitleBlock']} "
              f"sheet={pg['sheetComponents']} real={pg['realComponents']} "
              f"flags={pg['netflags']} wireGroups={pg['wireGroups']} "
              f"visiblePoints={pg['visiblePoints']} bbox={pg['bbox']}")
    print("-" * 78)
    agg = Counter((v["rule"], v["severity"]) for v in res["violations"] for _ in range(v["count"]))
    if agg:
        print("违规汇总（规则 / 级别 / 命中数）:")
        for (rule, sev), n in sorted(agg.items(), key=lambda kv: (-kv[1], kv[0][0])):
            print(f"  {rule:<12} {sev:<6} {n}")
    else:
        print("违规汇总: 无")
    print("-" * 78)
    for v in res["violations"]:
        print(f"* {v['rule']} [{v['severity']}] {v['page']}({v['pageName']}) x{v['count']}: {v['message']}")
        for it in v["items"]:
            print(f"    {it}")
    print("-" * 78)
    print("无法机检（需另取数据源）:")
    for u in res["unverifiable"]:
        print(f"  {u['rule']}: {u['reason']}\n      → {u['howToCheck']}")


def main(argv=None):
    ap = argparse.ArgumentParser(description="schematic frame / safe-area / title-block audit (offline)")
    ap.add_argument("--brief", nargs="+", required=True, help="schematic-brief detail JSON（可多个）")
    ap.add_argument("--out", default=None, help="输出 JSON 路径")
    ap.add_argument("--strict", action="store_true", help="warn 也当失败")
    ap.add_argument("--quiet", action="store_true", help="不打印文本摘要")
    args = ap.parse_args(argv)

    try:
        results = [check_brief(b) for b in args.brief]
    except (OSError, ValueError) as exc:
        print(json.dumps({"schema": OUT_SCHEMA, "ok": False,
                          "errors": [{"code": "BRIEF_UNREADABLE", "msg": str(exc)}]},
                         ensure_ascii=False))
        return 2

    for res in results:
        if not args.quiet:
            summarize(res)
            print("=" * 78)

    payload = results[0] if len(results) == 1 else {"schema": OUT_SCHEMA, "results": results}
    if args.out:
        Path(args.out).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        if not args.quiet:
            print("JSON 已写出:", args.out)

    bad = [v for r in results for v in r["violations"]
           if v["severity"] == "error" or (args.strict and v["severity"] == "warn")]
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
