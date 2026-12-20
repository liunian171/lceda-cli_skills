#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""L-079 ESP32-C3 原理图反馈审计（只读；消费 esp32c3-l079-probe.js 的活页探针输出）。

用法：
  lceda-pro open --path "<C3 .eprj3>" --headless true            # 或用户窗口会话
  lceda-pro invoke --session <sid> --code-file scripts/audit/esp32c3-l079-probe.js > probe.json
  python scripts/audit/esp32c3_l079_audit.py --probe probe.json --out findings.json

机械检出 L-079 用户反馈的 7 类问题（错误码与 scripts/lib/preflight.js ⑯~㉑ 对齐）：
  1) 器件 Designator/Name 显式字号非默认（fontSize 非 null）     → ATTR_FONT_NOT_DEFAULT
     另：Name={Value} 却 valueVisible=false 导致 10uF 值不显示    → VALUE_TEXT_HIDDEN
  2) ≥2 只电容共地行：地符号不在两端电容的水平中点 / 节点带拐弯  → CAP_GND_FLAG_NOT_CENTERED / CAP_GND_NODE_DOGLEG
  3) 去耦电容不在所连电源引脚的同侧（绕到 IC 下方/上方）          → DECOUPLING_CAP_WRONG_SIDE
  4) 网络标签文字框压到器件引脚 / 器件体（world pin hull+4）      → LABEL_TEXT_OVERLAPS_PIN / LABEL_TEXT_OVERLAPS_COMPONENT
  5) 内部短接开关代表脚选在背离网络其余成员质心的一侧              → SWITCH_NET_APPROACH_AGAINST_NET
  6) 同类（带 internal 短接的）开关网络离开方向不一致              → SWITCH_NET_APPROACH_SIDE_INCONSISTENT
  7) 同类开关网络标签相对最近分支节点方位不一致                    → SWITCH_NET_LABEL_SIDE_INCONSISTENT

边界：本脚本是「审查取证」用，不是写入闸门；写入闸门是 preflight.js + cluster-apply 模板
（create 前 assert*，errors 非空不写不 save）。文字框为近似模型（字号默认 10 / 字符宽 4.6 /
锚点左下，来自 P45 实测），rot≠0 的标签需渲染目检。
"""
from __future__ import annotations

import argparse
import json
import math
import re
from collections import defaultdict
from pathlib import Path

EPS = 1e-6
CHAR_W = 4.6          # 默认字号下每字符宽度（P45 实测：GND 14.8 / USB_DP 27.2）
BASE_FONT = 10.0      # fontSize=null 的默认视觉字号（P45）
BODY_PAD = 4.0        # 器件体 = world pin 外接框 ±4（与 preflight.assertLabelClearance 同口径）
POWER_RE = re.compile(r"^(\+.*|VCC.*|VDD.*|VBUS.*|VIN.*)$", re.IGNORECASE)
GROUND_NAMES = ("GND", "VSS", "GROUND", "EARTH")

ISSUE_MAP = {
    "ATTR_FONT_NOT_DEFAULT": "1",
    "VALUE_TEXT_HIDDEN": "1",
    "CAP_GND_FLAG_NOT_CENTERED": "2",
    "CAP_GND_NODE_DOGLEG": "2",
    "DECOUPLING_CAP_WRONG_SIDE": "3",
    "LABEL_TEXT_OVERLAPS_PIN": "4",
    "LABEL_TEXT_OVERLAPS_COMPONENT": "4",
    "SWITCH_NET_APPROACH_AGAINST_NET": "5",
    "SWITCH_NET_APPROACH_SIDE_INCONSISTENT": "6",
    "SWITCH_NET_LABEL_SIDE_INCONSISTENT": "7",
}


def is_ground(net):
    s = str(net or "").upper()
    return any(g in s for g in GROUND_NAMES)


def is_power(net):
    return bool(POWER_RE.match(str(net or "")))


def side_of(dx, dy):
    if abs(dx) < EPS and abs(dy) < EPS:
        return None
    if abs(dx) >= abs(dy):
        return "right" if dx > 0 else "left"
    return "up" if dy > 0 else "down"


def load_probe(path):
    raw = Path(path).read_text(encoding="utf-8-sig")
    i = raw.find("{")
    obj, _ = json.JSONDecoder().raw_decode(raw[i:])
    if isinstance(obj, dict) and "value" in obj and isinstance(obj["value"], dict):
        obj = obj["value"]
    if not isinstance(obj, dict) or "pages" not in obj:
        raise SystemExit("probe JSON has no pages[]; run esp32c3-l079-probe.js first")
    return obj


def src_groups(src_lines):
    """源 LINE 记录的 seg 是 y 取负的存储坐标（实测：P1/P2/P3 raw hit 0、neg 后 34/41/22 引脚命中）；
    这里统一翻回 world 坐标（y 向上为正），与 getAll 的 components/flags 同系。"""
    g = defaultdict(list)
    for sl in src_lines or []:
        x1, y1, x2, y2 = sl["seg"]
        g[(sl["group"], sl.get("net") or "")].append((x1, -y1, x2, -y2))
    return g


def audit(probe):
    issues = []

    def add(rule, page, msg, **detail):
        issues.append({"rule": rule, "userIssue": ISSUE_MAP.get(rule, ""), "page": page, "msg": msg, **detail})

    stats = {}
    for tag in ("P1", "P2", "P3"):
        p = (probe.get("pages") or {}).get(tag)
        if not p:
            continue
        comps = p.get("components") or []
        flags = p.get("flags") or []
        attrs = p.get("attrs") or []
        netmap = p.get("netMap") or {}
        src_lines = p.get("sourceLines") or []
        wire_ids = {w["id"] for w in (p.get("wires") or [])}
        comp_by_id = {c["id"]: c for c in comps}
        pin_at = {}
        for c in comps:
            for q in c.get("pins", []):
                pin_at[(q["x"], q["y"])] = (c["ref"], str(q["n"]), q)
        pin_net = {}
        for net, members in netmap.items():
            for m in members:
                pin_net[m] = net
        pin_pos = {f"{c['ref']}.{q['n']}": (q["x"], q["y"]) for c in comps for q in c.get("pins", [])}

        stats[tag] = {
            "name": p.get("name"), "uuid": p.get("uuid"), "drc": p.get("drc"),
            "wireGroups": len(p.get("wires") or []), "lineRecords": len(src_lines),
            "components": len(comps), "flags": len(flags),
            "nets": len(netmap), "connections": sum(len(v) for v in netmap.values()),
        }

        # ---- ① 属性字号 / 值文本可见性 -------------------------------------------
        for a in attrs:
            c = comp_by_id.get(a.get("parent") or "")
            if not c or a.get("key") not in ("Designator", "Name"):
                continue
            if a.get("fontSize") is not None:
                add("ATTR_FONT_NOT_DEFAULT", tag,
                    f"{c['ref']} 的 {a['key']} 属性 fontSize={a['fontSize']}（默认应为 null→继承默认），"
                    f"与同页其它器件字号不一致", ref=c["ref"], attr=a["key"], value=a.get("value"),
                    fontSize=a["fontSize"], attrId=a.get("id"))
            val = a.get("value")
            # 只把“参数值文本”={Value}（如 10uF/100nF）被隐藏当异常；={Manufacturer Part}（按键型号等）
            # 属可选显示，隐藏它是可读性取舍（E42：SW1/SW2 的长型号文字会与右接 GND 符号相压，故隐藏）。
            if a["key"] == "Name" and isinstance(val, str) and val.strip() == "={Value}" and a.get("visible") is False:
                add("VALUE_TEXT_HIDDEN", tag,
                    f"{c['ref']} 的 Name={val} 但 valueVisible=false → 器件值文本不显示（库模板带入）",
                    ref=c["ref"], attrId=a.get("id"), value=val)

        # ---- ② 电容共地行：地符号必须居中 + 无拐弯 --------------------------------
        groups = src_groups(src_lines)
        for (gid, net), segs in groups.items():
            if not is_ground(net):
                continue
            ep = set()
            for s in segs:
                ep.add((s[0], s[1]))
                ep.add((s[2], s[3]))
            touched = [pin_at[k] for k in ep if k in pin_at]
            if len(touched) < 2 or not all(r.startswith("C") for r, _n, _q in touched):
                continue
            ys = sorted({k[1] for k in ep if k in pin_at})
            if len(ys) != 1:
                continue
            y = ys[0]
            xs = sorted({k[0] for k in ep if k in pin_at})
            mid = (xs[0] + xs[-1]) / 2.0
            gf = [f for f in flags if is_ground(f.get("net")) and (f["x"], f["y"]) in ep]
            if not gf:
                continue
            off = [s for s in segs if abs(s[1] - y) > EPS or abs(s[3] - y) > EPS]
            names = [t[0] for t in touched]
            if off:
                add("CAP_GND_NODE_DOGLEG", tag,
                    f"电容 {names} 共地行 y={y} 的导线组 {gid[:10]} 含 {len(off)} 条离行线段（多余拐弯）",
                    group=gid, net=net, y=y, segments=[list(s) for s in segs])
            if not any(abs(f["x"] - mid) <= EPS and abs(f["y"] - y) <= EPS for f in gf):
                add("CAP_GND_FLAG_NOT_CENTERED", tag,
                    f"电容 {names} 共地行的 GND 符号应在两端电容水平中点 ({mid:g},{y})，"
                    f"实际在 {[(f['x'], f['y']) for f in gf]}（放在电容旁边）",
                    group=gid, net=net, expected={"x": mid, "y": y},
                    flags=[{"x": f["x"], "y": f["y"], "net": f.get("net")} for f in gf],
                    caps=[f"{r}.{n}" for r, n, _q in touched])

        # ---- ③ 去耦电容须在电源引脚同侧 ------------------------------------------
        for c in comps:
            if not re.match(r"^C\d+$", str(c["ref"])) or len(c.get("pins", [])) < 2:
                continue
            for pin in c.get("pins", []):
                net = pin_net.get(f"{c['ref']}.{pin['n']}")
                if not net or is_ground(net) or not is_power(net):
                    continue
                for chip in comps:
                    if chip is c or len(chip.get("pins", [])) < 4:
                        continue
                    cps = chip.get("pins", [])
                    same = [q for q in cps if pin_net.get(f"{chip['ref']}.{q['n']}") == net]
                    if not same:
                        continue
                    xs = [q["x"] for q in cps]
                    ys = [q["y"] for q in cps]
                    minx, maxx, miny, maxy = min(xs), max(xs), min(ys), max(ys)
                    sides = set()
                    for q in same:
                        if abs(q["x"] - minx) <= EPS:
                            sides.add("left")
                        if abs(q["x"] - maxx) <= EPS:
                            sides.add("right")
                        if abs(q["y"] - miny) <= EPS:
                            sides.add("bottom")
                        if abs(q["y"] - maxy) <= EPS:
                            sides.add("top")
                    if not sides:
                        continue
                    pos = set()
                    if c["x"] < minx - EPS:
                        pos.add("left")
                    if c["x"] > maxx + EPS:
                        pos.add("right")
                    if c["y"] < miny - EPS:
                        pos.add("bottom")
                    if c["y"] > maxy + EPS:
                        pos.add("top")
                    if not (sides & pos):
                        add("DECOUPLING_CAP_WRONG_SIDE", tag,
                            f"{c['ref']}（{net}）锚点 ({c['x']},{c['y']}) 落在 {chip['ref']} 的 "
                            f"{'/'.join(sorted(pos)) or 'inside'} 侧；{net} 引脚在 {'/'.join(sorted(sides))} 侧 → "
                            f"去耦电容应放到 IC 左侧（同侧邻近），而非 IC 下方",
                            ref=c["ref"], net=net, component=chip["ref"],
                            requiredSides=sorted(sides), actualSides=sorted(pos),
                            chipPinHull={"minX": minx, "maxX": maxx, "minY": miny, "maxY": maxy})

        # ---- ④ 标签文字框净空 ----------------------------------------------------
        labels = [a for a in attrs
                  if a.get("key") in ("Name", "Global Net Name") and a.get("visible") is not False
                  and a.get("parent") in wire_ids and a.get("value") not in (None, "")
                  and a.get("x") is not None and a.get("y") is not None and int(a.get("rot") or 0) % 360 == 0]
        for a in labels:
            txt = str(a["value"])
            k = (float(a["fontSize"]) / BASE_FONT) if a.get("fontSize") else 1.0
            box = (float(a["x"]), float(a["y"]),
                   float(a["x"]) + max(1, len(txt)) * CHAR_W * k,
                   float(a["y"]) + BASE_FONT * k)
            for c in comps:
                cps = c.get("pins", [])
                if not cps:
                    continue
                hit = next((q for q in cps if box[0] - EPS <= q["x"] <= box[2] + EPS
                            and box[1] - EPS <= q["y"] <= box[3] + EPS), None)
                if hit:
                    add("LABEL_TEXT_OVERLAPS_PIN", tag,
                        f"标签 {txt} 锚点 ({a['x']},{a['y']}) 文字框 [{box[0]:g}..{box[2]:.1f}, {box[1]:g}..{box[3]:g}] "
                        f"覆盖 {c['ref']}.{hit['n']} 引脚 ({hit['x']},{hit['y']})",
                        label=txt, labelAt=[a["x"], a["y"]], box=[round(v, 2) for v in box],
                        pin=f"{c['ref']}.{hit['n']}", pinAt=[hit["x"], hit["y"]])
                xs = [q["x"] for q in cps]
                ys = [q["y"] for q in cps]
                hull = (min(xs) - BODY_PAD, max(xs) + BODY_PAD, min(ys) - BODY_PAD, max(ys) + BODY_PAD)
                if min(box[2], hull[1]) - max(box[0], hull[0]) > EPS and min(box[3], hull[3]) - max(box[1], hull[2]) > EPS:
                    add("LABEL_TEXT_OVERLAPS_COMPONENT", tag,
                        f"标签 {txt} 文字框与器件 {c['ref']} 的引脚外接框+{BODY_PAD:g} 相交（压到符号体）",
                        label=txt, labelAt=[a["x"], a["y"]], box=[round(v, 2) for v in box], component=c["ref"],
                        pinHull={"x0": min(xs), "x1": max(xs), "y0": min(ys), "y1": max(ys)})

        # ---- ⑤⑥⑦ 内部短接开关的同类网络风格 -------------------------------------
        label_by_wire = defaultdict(list)
        wire_net = {w["id"]: w.get("net") or "" for w in (p.get("wires") or [])}
        for a in labels:
            label_by_wire[wire_net.get(a["parent"], "")].append(a)
        net_segs = defaultdict(list)
        for sl in src_lines:
            x1, y1, x2, y2 = sl["seg"]
            net_segs[sl.get("net") or ""].append((x1, -y1, x2, -y2))
        switch_comps = [c for c in comps if re.match(r"^SW\d+$", str(c["ref"])) and len(c.get("pins", [])) >= 4]
        entries = []
        for sw in switch_comps:
            for pin in sw.get("pins", []):
                net = pin_net.get(f"{sw['ref']}.{pin['n']}")
                if not net or is_ground(net) or is_power(net):
                    continue
                groups_here = [(gid, segs) for (gid, gn), segs in groups.items() if gn == net and
                               any((s[0], s[1]) == (pin["x"], pin["y"]) or (s[2], s[3]) == (pin["x"], pin["y"]) for s in segs)]
                local_ep = set()
                for _gid, gsegs in groups_here:
                    for s in gsegs:
                        local_ep.add((s[0], s[1]))
                        local_ep.add((s[2], s[3]))
                local_others = [pin_at[k] for k in local_ep if k in pin_at]
                others = [f"{r}.{n}" for r, n, _q in local_others
                          if r != sw["ref"] and pin_net.get(f"{r}.{n}") == net and f"{r}.{n}" in pin_pos]
                if not others:
                    others = [m for m in (netmap.get(net) or []) if not m.startswith(sw["ref"] + ".") and m in pin_pos]
                if not others:
                    continue
                cx = sum(pin_pos[m][0] for m in others) / len(others)
                cy = sum(pin_pos[m][1] for m in others) / len(others)
                expected = side_of(cx - pin["x"], cy - pin["y"])
                segs = [s for _gid, gs in groups_here for s in gs] or net_segs.get(net, [])
                approach = []
                for (x1, y1, x2, y2) in segs:
                    if (x1, y1) == (pin["x"], pin["y"]):
                        s = side_of(x2 - pin["x"], y2 - pin["y"])
                        if s:
                            approach.append(s)
                    elif (x2, y2) == (pin["x"], pin["y"]):
                        s = side_of(x1 - pin["x"], y1 - pin["y"])
                        if s:
                            approach.append(s)
                deg = defaultdict(int)
                for (x1, y1, x2, y2) in segs:
                    deg[(x1, y1)] += 1
                    deg[(x2, y2)] += 1
                branches = [pt for pt, d in deg.items() if d >= 3]
                label_side = None
                nearest_branch = None
                lab = None
                if branches:
                    here_labs = [a for a in labels if a.get("parent") in {gid for gid, _gs in groups_here}]
                    if not here_labs:
                        here_labs = label_by_wire.get(net, [])
                    lab = here_labs[0] if here_labs else None
                if lab is not None:
                    best = None
                    for bk in branches:
                        d = abs(lab["x"] - bk[0]) + abs(lab["y"] - bk[1])
                        if best is None or d < best:
                            best = d
                            nearest_branch = bk
                    if nearest_branch:
                        label_side = side_of(lab["x"] - nearest_branch[0], lab["y"] - nearest_branch[1])
                # 同组另一只（显式 NC 的）引脚：是否更靠近网络质心
                alt = None
                for q in sw.get("pins", []):
                    if q["n"] == pin["n"] or not q.get("nc"):
                        continue
                    s = side_of(cx - q["x"], cy - q["y"])
                    if s and s == expected:
                        alt = f"{sw['ref']}.{q['n']}"
                        break
                entries.append({
                    "page": tag, "net": net, "switch": sw["ref"], "pin": f"{sw['ref']}.{pin['n']}",
                    "pinAt": [pin["x"], pin["y"]], "expectedSide": expected,
                    "approachSides": sorted(set(approach)), "labelSide": label_side,
                    "nearestBranch": list(nearest_branch) if nearest_branch else None,
                    "altNcPinOnExpectedSide": alt,
                    "centroid": [round(cx, 2), round(cy, 2)],
                })
                if expected and approach and expected not in approach:
                    add("SWITCH_NET_APPROACH_AGAINST_NET", tag,
                        f"开关网络 {net} 从 {sw['ref']}.{pin['n']} ({pin['x']},{pin['y']}) 向 {'/'.join(sorted(set(approach)))} 走线，"
                        f"但网络其余成员质心在 {expected} 侧"
                        + (f"；同组显式 NC 脚 {alt} 正位于该侧（应按就近原则改用它，{sw['ref']}.{pin['n']} 改 NC）" if alt else ""),
                        group=net, pin=f"{sw['ref']}.{pin['n']}", expectedSide=expected,
                        approachSides=sorted(set(approach)), altNcPin=alt)
        if len(entries) >= 2:
            a_sides = {e["approachSides"][0] for e in entries if e["approachSides"]}
            if len(a_sides) > 1:
                add("SWITCH_NET_APPROACH_SIDE_INCONSISTENT", tag,
                    f"同类开关网络从开关脚引出的方向不一致：{[(e['net'], e['approachSides']) for e in entries]}",
                    entries=entries)
            l_sides = {e["labelSide"] for e in entries if e["labelSide"]}
            if len(l_sides) > 1:
                add("SWITCH_NET_LABEL_SIDE_INCONSISTENT", tag,
                    "同类开关网络的标签相对最近分支节点方位不一致（EN 在左、IO9 在右）："
                    + ", ".join(f"{e['net']}@{e['labelSide']}(near {e['nearestBranch']})" for e in entries),
                    entries=entries)
            stats[tag]["switchNets"] = entries

    counts = defaultdict(int)
    for it in issues:
        counts[it["rule"]] += 1
    return {
        "schema": "lceda-l079-audit-v1",
        "ok": True,
        "project": probe.get("project"),
        "pagesInfo": probe.get("pagesInfo"),
        "pages": stats,
        "errorCounts": dict(sorted(counts.items())),
        "totalErrors": len(issues),
        "issues": issues,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--probe", required=True, help="esp32c3-l079-probe.js 的原始信封 JSON")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    probe = load_probe(args.probe)
    res = audit(probe)
    txt = json.dumps(res, ensure_ascii=False, indent=2) + "\n"
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(txt, encoding="utf-8")
    print(json.dumps({"ok": res["ok"], "totalErrors": res["totalErrors"],
                      "errorCounts": res["errorCounts"]}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
