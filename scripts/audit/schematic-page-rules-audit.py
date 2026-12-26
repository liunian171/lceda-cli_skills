#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""schematic-page-rules-audit.py —— 活页 skill 硬约束审计（离线，输入 schematic-brief detail JSON）

为什么需要它：`scripts/lib/preflight.js` 是**生成期**断言（输入簇规格，写前拦截）；本脚本审的是
**已经落盘**的页面（输入 `schematic-brief.js --args '{"detail":true}'` 输出），两者不互相替代。

覆盖的规则（编号对应 AGENTS.md 硬约束 / SKILL.md）：
  GRID_OFF_5         器件/旗标/导线端点未落 5 单位栅格（约束 16/19①）
  SEG_ZERO / SEG_DIAG  零长段 / 斜线段（19②）
  CAP_NOT_VERTICAL   去耦/滤波电容两脚不同 x（18）
  CAP_POLARITY_INVERTED  非地端 y <= 地端 y（18/19⑫）
  SINGLE_PIN_FLAG_FOLDED / _DIAG / _SHORT  单脚—单 flag 非单段直线或过短（15/17，19⑪）
  FLAG_BODY_OVERLAPS_WIRE  netflag 本体与来线同侧（15，19⑩）
  LABEL_OVER_PIN      标签文字近似包围盒压引脚端点（22 ⑯）
  CAP_GND_FLAG_NOT_SHARED / NOT_CENTERED  同排电容 GND 未共用/未居中（22 ⑰；L-230：按 x 间距≤150 切局部簇判定，
                                          多通道平铺页不同通道的同 y 电容互不牵连）
  DECOUPLING_CAP_TOO_FAR  去耦电容离所服务器件同网引脚过远（22 ⑱/㉔）
  WIRE_CROSSES_BODY   导线穿越器件引脚包络内部（23 ㉗）
  LOCAL_NET_NOT_SHARED_TREE  同页同网 ≥2 脚但没有任何一棵含 ≥2 脚的导线树（23 ㉓；L-230：若该网本页每个脚
                                          都由同网 netflag 收尾（约束 17 允许的同名全局符号）则降级 warn，
                                          仅“可见 Name 标签冒充共享网”保持 error）
  POWER_NET_USES_NAME_LABEL  电源/地网用可见 Name 标签而非 netflag（23 ㉒）

输入格式（brief value）：{pages:[{name,uuid,components:[{ref,x,y,rot,pins:[{n,x,y,nc}]}],
  netflags:[{net,x,y,rot}],wireGroups:[{net,segments:[[x1,y1,x2,y2]],labels:[{text,x,y,visible}]}]}],
  netMap:{net:[ "REF.PIN", ...]}}

用法：
  python scripts/audit/schematic-page-rules-audit.py --brief design/x-brief-detail.json --out design/x-rules.json
  python scripts/audit/schematic-page-rules-audit.py --brief ... --page P1 --strict
退出码：0 = 无 error（warn 允许）；1 = 有 error 或解析失败。`--strict` 把 warn 也当失败。
"""
import argparse
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

GND_NETS = {"GND", "AGND", "PGND"}
POWER_NETS = GND_NETS | {"+3V3", "3V3", "5V", "+5V", "VMOT", "VBAT_IN", "VBAT_OUT", "SW_OUT",
                         "VBAT_F", "CORE_5V", "CORE_3V3", "6V", "VIN"}
WARN_RULES = {"LABEL_OVER_PIN", "CAP_POLARITY_INVERTED",
              "LONG_WIRE_SPANS_ZONE"}
EPS = 1e-6

# ㉓ 的作用域阈值（2026-12-26 用户确认）：brief 不含分区框（RECT），无法用「框」定义簇，
# 故用「两脚曼哈顿距离」代替「同一功能簇」。超过此值视为跨簇，不强制连树。
CLUSTER_RADIUS = 120
# 长线阈值：图幅 1170×825，400 约 1/3 页宽。超过视为「横穿功能区」。
LONG_SEG = 400
# 连接器/接口类器件位号前缀。用户 2026-12-26 口径：连接器引脚一律经 netflag 接入，
# 不得与主电路拉长线直连。
CONNECTOR_PREFIXES = ("J", "CN", "USB", "XT", "DC", "CON", "JP")

# 原生 DRC（EDA 自带）白名单。必须与 rules/sch-rules.yaml 的 native_drc_policy 一致，
# 由 tests/test_sch_rules_table.py 交叉校验。
#   zero   = 必须为 0，出现即 error（这类本就该修掉）
#   waived = 已知且接受，出现记 info（显式豁免，不允许沉默地忽略）
NATIVE_DRC_POLICY = {
    "ATTRMATCHCODE": "zero",        # 属性与符号定义不匹配（Name/位号存的是字面量）
    "CHECKFLOATPIN": "zero",        # 引脚悬空 / 未打 NC
    "OBJECTOUTSIDESHEET": "zero",   # 图元落在图框外
    "SHOWDANDLING": "waived",       # 悬空引脚提示；嘉立创EDA 对多脚符号恒报，不影响连通性
}
NATIVE_DRC_KNOWN_HINT = "如需新增白名单项，改 rules/sch-rules.yaml 的 native_drc_policy 与本常量，并同轮更新正文"


def on_grid(v):
    return abs(float(v) / 5.0 - round(float(v) / 5.0)) < EPS


def load_brief(path):
    raw = Path(path).read_text(encoding="utf-8", errors="ignore")
    i = raw.find("{")
    obj, _ = json.JSONDecoder().raw_decode(raw[i:])
    if isinstance(obj, dict) and isinstance(obj.get("value"), dict):
        return obj["value"]
    return obj


def seg_kind(s):
    x1, y1, x2, y2 = s
    if x1 == x2 and y1 == y2:
        return "zero"
    if x1 != x2 and y1 != y2:
        return "diag"
    return "ortho"


class Audit:
    def __init__(self):
        self.findings = []

    def add(self, page, rule, detail, severity=None):
        sev = severity or ("warn" if rule in WARN_RULES else "error")
        self.findings.append({"page": page, "rule": rule, "severity": sev, "detail": detail})


def net_of_pin(netmap, ref, pin):
    hits = [k for k, v in netmap.items() if f"{ref}.{pin}" in v]
    return hits[0] if hits else None


def is_connector(ref):
    """连接器/接口类器件（J*, CN*, USB*, XT*, DC*, CON*, JP*）。

    用户 2026-12-26 明确：连接器引脚一律通过 netflag 接入，不得与主电路拉长线直连。
    这类引脚不受「同簇必须连树」（㉓）约束，但受「长线横穿」（LONG_WIRE_SPANS_ZONE）约束。
    """
    return str(ref or "").upper().startswith(CONNECTOR_PREFIXES)


def audit_page(pg, netmap, au):
    name = pg.get("name") or pg.get("uuid")
    comps = pg.get("components") or []
    flags = pg.get("netflags") or []
    groups = pg.get("wireGroups") or []
    if not comps and not groups:
        return
    pin_pts = []
    for c in comps:
        for p in c.get("pins") or []:
            if p.get("x") is None:
                continue
            pin_pts.append((c["ref"], str(p["n"]), p["x"], p["y"], bool(p.get("nc"))))

    # 1) 栅格
    for c in comps:
        if not (on_grid(c["x"]) and on_grid(c["y"])):
            au.add(name, "GRID_OFF_5", f'comp {c["ref"]}@({c["x"]},{c["y"]})')
        for p in c.get("pins") or []:
            if p.get("x") is None:
                continue
            if not (on_grid(p["x"]) and on_grid(p["y"])):
                au.add(name, "GRID_OFF_5", f'pin {c["ref"]}.{p["n"]}@({p["x"]},{p["y"]})')
    for f in flags:
        if not (on_grid(f["x"]) and on_grid(f["y"])):
            au.add(name, "GRID_OFF_5", f'flag {f["net"]}@({f["x"]},{f["y"]})')
    for g in groups:
        for s in g.get("segments") or []:
            if not all(on_grid(v) for v in s):
                au.add(name, "GRID_OFF_5", f'seg {g.get("net")} {s}')

    # 2) 段形
    for g in groups:
        for s in g.get("segments") or []:
            k = seg_kind(s)
            if k == "zero":
                au.add(name, "SEG_ZERO", f'{g.get("net")} {s}')
            elif k == "diag":
                au.add(name, "SEG_DIAG", f'{g.get("net")} {s}')

    # 3) 电容朝向/极性
    for c in comps:
        ref = str(c.get("ref") or "")
        if not ref.upper().startswith("C"):
            continue
        pins = [p for p in (c.get("pins") or []) if p.get("x") is not None]
        if len(pins) != 2:
            continue
        p1, p2 = pins[0], pins[1]
        if p1["x"] != p2["x"]:
            au.add(name, "CAP_NOT_VERTICAL", f"{ref} pins x={p1['x']},{p2['x']}")
            continue
        n1 = net_of_pin(netmap, ref, p1["n"])
        n2 = net_of_pin(netmap, ref, p2["n"])
        gnd = [p for p, n in ((p1, n1), (p2, n2)) if n in GND_NETS]
        if len(gnd) == 1:
            gp = gnd[0]
            other = p2 if gp is p1 else p1
            if not (other["y"] > gp["y"]):
                au.add(name, "CAP_POLARITY_INVERTED", f"{ref} nonGND y={other['y']} <= GND y={gp['y']}")

    # 4) 单脚—单 flag 直连 + netflag 朝向
    flag_pts = [(f["net"], f["x"], f["y"], int(f.get("rot") or 0)) for f in flags]
    flag_by_anchor = {(x, y): (net, rot) for net, x, y, rot in flag_pts}
    for g in groups:
        segs = g.get("segments") or []
        if not segs:
            continue
        cnt = Counter()
        for s in segs:
            cnt[(s[0], s[1])] += 1
            cnt[(s[2], s[3])] += 1
        ends = [p for p, n in cnt.items() if n == 1]
        hit_pins = [q for q in pin_pts if (q[2], q[3]) in ends]
        hit_flags = [e for e in ends if e in flag_by_anchor]
        if len(hit_pins) == 1 and len(hit_flags) == 1:
            # detail 必须带坐标与位号：否则报告里无法指认"哪个元件上的旗标"
            pq = hit_pins[0]
            fa = hit_flags[0]
            where = f"引脚={pq[0]}.{pq[1]}@({pq[2]},{pq[3]}) 旗标@{fa[0]},{fa[1]} segs={len(segs)}"
            if len(segs) != 1:
                # 2026-12-26 降为 info：UNO R3 实测 12 处折线都有正当理由——
                # 避让下方网络（R4.2）、必须连到连接器上方（J1.A1B12）、旗标默认朝向（U2.16/F1.1）、
                # 多个标识朝上放以防重叠（U3.1）。正交走线绕障必然产生折线，
                # 真正的「压线」问题由 FLAG_BODY_OVERLAPS_WIRE 覆盖。
                au.add(name, "SINGLE_PIN_FLAG_FOLDED", f'{g.get("net")} {where}', severity="info")
            else:
                s = segs[0]
                if seg_kind(s) != "ortho":
                    au.add(name, "SINGLE_PIN_FLAG_DIAG", f'{g.get("net")} {where}')
                elif max(abs(s[2] - s[0]), abs(s[3] - s[1])) < 20:
                    au.add(name, "SINGLE_PIN_FLAG_SHORT", f'{g.get("net")} {where}')
        # 朝向：取锚点所在段的另一端
        for anchor in hit_flags:
            net, rot = flag_by_anchor[anchor]
            ax, ay = anchor
            seg = None
            for s in segs:
                if (s[0], s[1]) == anchor or (s[2], s[3]) == anchor:
                    seg = s
                    break
            if seg is None:
                continue
            px, py = (seg[2], seg[3]) if (seg[0], seg[1]) == anchor else (seg[0], seg[1])
            is_gnd = net in GND_NETS
            if ax == px:  # 竖直来线
                # Power rot0 本体朝 +y；Ground rot0 本体朝 -y
                body = (1 if rot % 360 == 0 else -1) * (-1 if is_gnd else 1)
                if not (math.copysign(1, ay - py) == body):
                    au.add(name, "FLAG_BODY_OVERLAPS_WIRE", f"{net}@{ax},{ay} rot={rot} from ({px},{py})")
            else:  # 水平来线：本体应竖直（rot0/rot180 视为竖直）
                if rot % 180 != 0:
                    au.add(name, "FLAG_BODY_OVERLAPS_WIRE", f"{net}@{ax},{ay} rot={rot} horizontal-feed")

    # 5) 标签压引脚
    for g in groups:
        for l in g.get("labels") or []:
            txt = str(l.get("text") or "")
            if not l.get("visible") or not txt or l.get("x") is None:
                continue
            w, h = 4.6 * len(txt), 12
            x0, y0 = l["x"], l["y"]
            for (ref, pn, px, py, nc) in pin_pts:
                if x0 - 2 <= px <= x0 + w + 2 and y0 - 2 <= py <= y0 + h + 2:
                    au.add(name, "LABEL_OVER_PIN", f"{txt}@{x0},{y0} vs {ref}.{pn}")

    # 6) 同排电容 GND 共用/居中
    #    L-230 修订：多通道页（同一套局部电路平铺 N 份）里，不同通道的电容会落在同一个页面 y 上，
    #    但它们不是“同一排”局部去耦。按 x 间距 >CLUSTER_W 切成局部簇后逐簇判定（单簇页行为不变）。
    CLUSTER_W = 150
    rows = defaultdict(list)
    for c in comps:
        ref = str(c.get("ref") or "")
        if not ref.upper().startswith("C"):
            continue
        for p in c.get("pins") or []:
            if p.get("x") is None:
                continue
            if net_of_pin(netmap, ref, p["n"]) in GND_NETS:
                rows[p["y"]].append((ref, p["x"]))
    for y, members in rows.items():
        if len(members) < 2:
            continue
        members = sorted(members, key=lambda m: m[1])
        clusters = []
        for m in members:
            if clusters and m[1] - clusters[-1][-1][1] <= CLUSTER_W:
                clusters[-1].append(m)
            else:
                clusters.append([m])
        for cluster in clusters:
            if len(cluster) < 2:
                continue
            x0 = min(m[1] for m in cluster)
            x1 = max(m[1] for m in cluster)
            near = [f for f in flag_pts if f[0] in GND_NETS and abs(f[2] - y) <= 30
                    and x0 - CLUSTER_W <= f[1] <= x1 + CLUSTER_W]
            # 约束 17：同排电容 GND 可以“共用旗标”，也可以被同一棵 GND 导线树直接串起来
            #（共用母线）。后者不应再被要求额外补旗标。
            tree_ids = set()
            for (ref, gx) in cluster:
                for gi, g in enumerate(groups):
                    if g.get("net") not in GND_NETS:
                        continue
                    ends = set()
                    for sgm in g.get("segments") or []:
                        ends.add((sgm[0], sgm[1]))
                        ends.add((sgm[2], sgm[3]))
                    if (gx, y) in ends:
                        tree_ids.add(gi)
            if len(tree_ids) == 1 and len(cluster) >= 2:
                continue
            if len(near) >= len(cluster):
                au.add(name, "CAP_GND_FLAG_NOT_SHARED",
                       f"y={y} caps={len(cluster)} gndFlags={len(near)} x={x0}..{x1}")
                center = (x0 + x1) / 2.0
                if not any(abs(f[1] - center) <= 20 for f in near):
                    au.add(name, "CAP_GND_FLAG_NOT_CENTERED",
                           f"y={y} center={center} flags={[f[1] for f in near]}")

    # 7) 去耦电容离目标过远（启发式：同网最近的非电容器件）
    # 2026-12-26 修正：原来只找 U*，把晶振负载电容判成"离 MCU 太远"——但负载电容本就该
    # 贴近**晶振 Y1**（实测 C3/C4 距 Y1 仅 50/45，距 U1 却是 525/380）。目标改为同网任意非 C 器件。
    for c in comps:
        ref = str(c.get("ref") or "")
        if not ref.upper().startswith("C"):
            continue
        for p in c.get("pins") or []:
            if p.get("x") is None:
                continue
            n = net_of_pin(netmap, ref, p["n"])
            if not n or n in GND_NETS:
                continue
            best = None
            for (r2, pn2, x2, y2, nc2) in pin_pts:
                if r2 == ref or str(r2).upper().startswith("C"):
                    continue
                if net_of_pin(netmap, r2, pn2) != n:
                    continue
                d = abs(x2 - p["x"]) + abs(y2 - p["y"])
                best = d if best is None else min(best, d)
            if best is not None and best > 120:
                # 2026-12-26 降为 info（用户确认）：原理图是逻辑连接图，距离无电气意义；
                # 并联去耦电容天生一近一远（UNO R3 的 C11=110/C6=180 就属此类），
                # 按「每颗都必须 <=120」必然误报。真正的距离约束在 PCB 阶段。
                au.add(name, "DECOUPLING_CAP_TOO_FAR", f"{ref}.{p['n']} net={n} manhattan={best}",
                       severity="info")

    # 8) 导线穿器件本体（内缩引脚包络）
    for g in groups:
        for s in g.get("segments") or []:
            if seg_kind(s) != "ortho":
                continue
            x1, y1, x2, y2 = s
            for c in comps:
                ps = [p for p in (c.get("pins") or []) if p.get("x") is not None]
                if len(ps) < 3:
                    continue
                xs = [p["x"] for p in ps]
                ys = [p["y"] for p in ps]
                bx0, bx1, by0, by1 = min(xs) + 1, max(xs) - 1, min(ys) + 1, max(ys) - 1
                if bx1 <= bx0 or by1 <= by0:
                    continue
                own = {(p["x"], p["y"]) for p in ps}
                if (x1, y1) in own or (x2, y2) in own:
                    continue
                if x1 == x2:
                    lo, hi = sorted((y1, y2))
                    ov = min(hi, by1) - max(lo, by0)
                    inside = bx0 < x1 < bx1 and ov > 5
                else:
                    lo, hi = sorted((x1, x2))
                    ov = min(hi, bx1) - max(lo, bx0)
                    inside = by0 < y1 < by1 and ov > 5
                if inside:
                    au.add(name, "WIRE_CROSSES_BODY", f'{g.get("net")} {s} over {c["ref"]}')

    # 9) 同网局部共享树（2026-12-26 按用户口径重构，见 docs/sch-rules.md §5）
    #
    # 三条判据（按顺序短路）：
    #   ① 全部脚都在同一棵 >=2 脚的树里 → 合规（最理想画法）
    #   ② 电源/地等特殊网：必须靠同网 netflag 分发。可见 Name 标签**不算**合法替代（㉒ 的机检落地）
    #   ③ 普通信号网：允许网络标签/旗标跨簇连接；但同簇（曼哈顿 <= CLUSTER_RADIUS）内必须真有连接
    #
    # 两处历史修正：
    #   - L-230/L-234：原来只看导线树，UNO R3 的「导线+同名标签」分段画法被判成断网（31 条误报）。
    #   - 2026-12-26 修回归：原先把 netflag 与可见 Name 标签混在一个 visual 计数器里，
    #     `>=2 就整条跳过`，等于放过了 ㉓ 明禁的「同名短桩标签冒充共享网」。
    #     现在拆成 flag_cnt / label_cnt：旗标可豁免，标签只对信号网有效。
    #   - 连接器脚不受判据③约束（一律经 netflag 接入，由 LONG_WIRE_SPANS_ZONE 管长线）。
    flag_cnt = Counter(f[0] for f in flag_pts)
    label_cnt = Counter()
    for g in groups:
        for l in g.get("labels") or []:
            txt = str(l.get("text") or "")
            if l.get("visible") and txt:
                label_cnt[txt] += 1

    pin_xy = {(r, pp): (x, y) for (r, pp, x, y, nc) in pin_pts}
    tree_pins = defaultdict(set)      # net -> 被「含 >=2 脚的树」覆盖的脚
    for g in groups:
        coords = set()
        for s in g.get("segments") or []:
            coords.add((s[0], s[1]))
            coords.add((s[2], s[3]))
        hits = {(r, pp) for (r, pp, x, y, nc) in pin_pts if not nc and (x, y) in coords}
        if len(hits) >= 2:
            tree_pins[g.get("net")] |= hits

    pins_by_net = defaultdict(list)
    for (ref, pn, x, y, nc) in pin_pts:
        if nc:
            continue
        n = net_of_pin(netmap, ref, pn)
        if n:
            pins_by_net[n].append((ref, pn))

    for n, plist in pins_by_net.items():
        if len(plist) < 2:
            continue
        covered = tree_pins.get(n, set())
        nflag, nlabel = flag_cnt.get(n, 0), label_cnt.get(n, 0)

        # ① 全部脚在同一棵树 → 合规
        if all(p in covered for p in plist):
            continue

        if n in POWER_NETS:
            # ② 特殊网：每个脚要么在该网的树里，要么落在「同网 flag 收尾」的桩线上
            stubbed = True
            for (ref, pn) in plist:
                if (ref, pn) in covered:
                    continue
                ok = False
                for g in groups:
                    if g.get("net") != n:
                        continue
                    segs = g.get("segments") or []
                    verts, cnt = set(), Counter()
                    for s in segs:
                        verts.add((s[0], s[1]))
                        verts.add((s[2], s[3]))
                        cnt[(s[0], s[1])] += 1
                        cnt[(s[2], s[3])] += 1
                    ends = {p for p, k in cnt.items() if k == 1}
                    if (pin_xy[(ref, pn)] in verts
                            and any(f[0] == n and (f[1], f[2]) in ends for f in flag_pts)):
                        ok = True
                        break
                if not ok:
                    stubbed = False
                    break
            if stubbed and nflag >= 2:
                continue
            sev = "error" if nlabel else "warn"
            au.add(name, "LOCAL_NET_NOT_SHARED_TREE",
                   f"net={n} pins={len(plist)} flags={nflag} labels={nlabel}：特殊网须用 netflag 分发",
                   severity=sev)
            continue

        # ③ 普通信号网：靠名字跨簇连接视为合规
        if nflag + nlabel >= 2:
            continue
        bad = []
        for i in range(len(plist)):
            for j in range(i + 1, len(plist)):
                r1, p1 = plist[i]
                r2, p2 = plist[j]
                if is_connector(r1) or is_connector(r2):
                    continue                      # 连接器脚不受同簇连树约束
                a, b = pin_xy[(r1, p1)], pin_xy[(r2, p2)]
                if abs(a[0] - b[0]) + abs(a[1] - b[1]) > CLUSTER_RADIUS:
                    continue                      # 跨簇，不强制连树
                bad.append(f"{r1}.{p1}~{r2}.{p2}")
        if bad:
            au.add(name, "LOCAL_NET_NOT_SHARED_TREE",
                   f"net={n} 同簇(曼哈顿<={CLUSTER_RADIUS})未连: {', '.join(bad[:6])}",
                   severity="error")

    # 10) 电源/地网用 Name 标签
    for g in groups:
        n = g.get("net")
        if n not in POWER_NETS:
            continue
        has_flag = any((f[0] == n and ((f[1], f[2]) in {(s[0], s[1]) for s in g.get("segments") or []}
                                       or (f[1], f[2]) in {(s[2], s[3]) for s in g.get("segments") or []})) for f in flag_pts)
        vis = [l for l in (g.get("labels") or []) if l.get("visible") and str(l.get("text")) == n]
        if vis and not has_flag:
            au.add(name, "POWER_NET_USES_NAME_LABEL", f"net={n} label@{vis[0].get('x')},{vis[0].get('y')}")

    # 11) 长线横穿功能区（2026-12-26 新增，用户 2026-12-26 明确口径）
    #
    # 起因：H750 驱动板把连接器 J1.1 与 F1.1 用一根实线沿页顶 y=750 横穿全页连起来，
    # 使连接器与主电路直连。此前条文没有任何一条禁止「拉长线横穿」，于是"连线"成了
    # 唯一能过审计的选择。本条补上这个缺口。
    # 判据：树内存在长度 > LONG_SEG 的线段；该树含连接器脚 → error（须改 netflag），否则 warn。
    for g in groups:
        segs = g.get("segments") or []
        long_segs = [s for s in segs if len(s) >= 4
                     and max(abs(s[2] - s[0]), abs(s[3] - s[1])) > LONG_SEG]
        if not long_segs:
            continue
        coords = set()
        for s in segs:
            coords.add((s[0], s[1]))
            coords.add((s[2], s[3]))
        refs_here = {r for (r, pp, x, y, nc) in pin_pts if (x, y) in coords}
        conn = sorted(r for r in refs_here if is_connector(r))
        span = max(max(abs(s[2] - s[0]), abs(s[3] - s[1])) for s in long_segs)
        gid = str(g.get("id"))[:8]
        if conn:
            au.add(name, "LONG_WIRE_SPANS_ZONE",
                   f"树 {gid} 含 {len(long_segs)} 条长段(最长 {span}>{LONG_SEG}) 且含连接器 {conn}："
                   f"连接器须经 netflag 接入，不得拉长线直连主电路", severity="error")
        else:
            au.add(name, "LONG_WIRE_SPANS_ZONE",
                   f"树 {gid} 含 {len(long_segs)} 条长段(最长 {span}>{LONG_SEG})，考虑改用 netflag 断开",
                   severity="warn")


def audit_native_drc(pages, au):
    """把 EDA 原生 DRC 纳入规则体系：白名单外=error，登记为 zero 的仍报=error，登记为 waived 的=info。

    原生 DRC 是**工程级**结果——`schematic-brief` 会把它复制到每一页（实测三页字节一致）。
    因此这里跨页去重后只审一次，否则 N 页就会得到 N 倍重复计数。
    """
    items, seen, has_data = [], set(), False
    for pg in pages:
        drc = pg.get("drc")
        if not isinstance(drc, dict) or "items" not in drc:
            continue
        has_data = True
        for it in drc.get("items") or []:
            key = (str(it.get("rule")), tuple(it.get("prims") or ()))
            if key in seen:
                continue
            seen.add(key)
            items.append(it)
    if not has_data:
        au.add("-", "SCH-DRC-04", "brief 不含原生 DRC 数据（pg.drc.items 缺失），无法判定——不得当作通过",
               severity="error")
        return None
    by_rule = defaultdict(list)
    for it in items:
        by_rule[str(it.get("rule"))].append(it.get("prims") or [])
    for nm, prims in sorted(by_rule.items()):
        n = len(prims)
        sample = [str(p) for ps in prims[:3] for p in ps][:3]
        pol = NATIVE_DRC_POLICY.get(nm)
        if pol is None:
            au.add("-", "SCH-DRC-01",
                   f"未登记的原生 DRC 规则 {nm} x{n} prims={sample}（{NATIVE_DRC_KNOWN_HINT}）",
                   severity="error")
        elif pol == "zero":
            au.add("-", "SCH-DRC-02", f"应为 0 的原生 DRC 仍在报 {nm} x{n} prims={sample}", severity="error")
        else:
            au.add("-", "SCH-DRC-03", f"已显式豁免的原生 DRC {nm} x{n}", severity="info")
    return {nm: len(v) for nm, v in by_rule.items()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--brief", required=True)
    ap.add_argument("--out")
    ap.add_argument("--page", help="只审指定页（名称或 uuid）")
    ap.add_argument("--strict", action="store_true", help="warn 也判失败")
    ap.add_argument("--max-error", type=int, default=0)
    a = ap.parse_args()
    try:
        d = load_brief(a.brief)
    except Exception as e:  # noqa: BLE001
        print(f"PARSE_FAIL {e}", file=sys.stderr)
        return 1
    netmap = d.get("netMap") or {}
    au = Audit()
    for pg in d.get("pages") or []:
        if a.page and a.page not in (pg.get("name"), pg.get("uuid")):
            continue
        audit_page(pg, netmap, au)
    native = audit_native_drc(d.get("pages") or [], au)
    errs = [f for f in au.findings if f["severity"] == "error"]
    warns = [f for f in au.findings if f["severity"] == "warn"]
    by_rule = Counter(f["rule"] for f in au.findings)
    by_page = Counter(f["page"] for f in au.findings)
    ok = len(errs) <= a.max_error and (not a.strict or not warns)
    out = {
        "schema": "schematic-page-rules-audit/v1",
        "ok": ok,
        "brief": str(a.brief),
        "pageFilter": a.page,
        "counts": {"error": len(errs), "warn": len(warns), "total": len(au.findings)},
        "byRule": dict(by_rule),
        "byPage": dict(by_page),
        "nativeDrc": native,
        "findings": au.findings,
    }
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("ok", "counts", "byRule", "byPage")}, ensure_ascii=False))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
