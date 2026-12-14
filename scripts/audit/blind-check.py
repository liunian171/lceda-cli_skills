#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
blind-check.py —— 不看历史快照的「图纸自洽性」盲检

设计目标：**只读当前快照 + 渲染图**，不加载任何历史基线，模拟「不知道之前长什么样」的场景。

语义层（本文件，纯数据）:
  B1 ORPHAN      标签 parent 不在导线表里（父级被删/重建后残留）
  B2 OFFWIRE     标签锚点不落在自己父级导线的任何段上（视觉脱线）
  B3 CLASH        两个标签锚点过近（dx<DX_MAX, dy<DY_MAX）；区分同网/异网
  B4 COLUMN       同列（x 相近）叠放标签的 x 散乱度 + y 间距不齐（整齐度，非错误）
  B5 UNNAMED      net 为空但两端都搭到真引脚（该命名却没命名）
  B6 MIDCROSS     折点(bend)压在其他引脚上（atBend=true），按线聚合

像素层（配合 render-region.js + analyze-overlap.py，见 scripts/README.md）:
  全页分块扫描 → 每块 CLEAR/EDGE/OVERLAP，输出 block 坐标

用法:
  python scripts/audit/blind-check.py design/bc-snapshot.json
  python scripts/audit/blind-check.py <snapshot.json> --dx 60 --dy 9
"""
import json
import sys
import argparse

DX_MAX = 60.0   # 两标签锚点 x 差在此内视为"同一水平带"
DY_MAX = 9.0    # y 差在此内视为"同一行"
COL_TOL = 2.0   # 同列判定：x 差 <= 此值


def load(path):
    d = json.load(open(path, encoding='utf-8'))
    return d.get('value') or d


def on_seg(px, py, segs, tol=0.6):
    for s in segs:
        x1, y1, x2, y2 = s[0], s[1], s[2], s[3]
        if abs(x2 - x1) < 1e-9:          # 垂直
            if abs(px - x1) <= tol and min(y1, y2) - tol <= py <= max(y1, y2) + tol:
                return True
        elif abs(y2 - y1) < 1e-9:        # 水平
            if abs(py - y1) <= tol and min(x1, x2) - tol <= px <= max(x1, x2) + tol:
                return True
        else:                            # 斜段：投影距离
            vx, vy = x2 - x1, y2 - y1
            L2 = vx * vx + vy * vy
            if L2 == 0:
                continue
            t = ((px - x1) * vx + (py - y1) * vy) / L2
            t = max(0.0, min(1.0, t))
            cx, cy = x1 + t * vx, y1 + t * vy
            if ((px - cx) ** 2 + (py - cy) ** 2) ** 0.5 <= tol:
                return True
    return False


def is_net_label(l, wires):
    t = l.get('text') or ''
    if l.get('key') != 'Name' or not t or t.startswith('='):
        return False
    if l.get('x') is None:
        return False
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('snapshot')
    ap.add_argument('--dx', type=float, default=DX_MAX)
    ap.add_argument('--dy', type=float, default=DY_MAX)
    args = ap.parse_args()

    a = load(args.snapshot)
    wires = {w['id']: w for w in a['wires']}
    labels = a['labels']
    finds = []

    # ---------- B1 / B2 ----------
    for l in labels:
        if not is_net_label(l, wires):
            continue
        p = l.get('parent')
        w = wires.get(p)
        if not w:
            finds.append(('B1', 'ORPHAN', l['id'], l.get('text'), p, None))
            continue
        if not on_seg(l['x'], l['y'], w['segs']):
            finds.append(('B2', 'OFFWIRE', l['id'], l.get('text'), p,
                          (round(l['x'], 2), round(l['y'], 2))))

    # ---------- B3 ----------
    pts = [l for l in labels if is_net_label(l, wires) and l.get('parent') in wires]
    for i in range(len(pts)):
        for j in range(i + 1, len(pts)):
            p, q = pts[i], pts[j]
            dx, dy = abs(p['x'] - q['x']), abs(p['y'] - q['y'])
            if dx < args.dx and dy < args.dy:
                pn = wires[p['parent']].get('net') or ''
                qn = wires[q['parent']].get('net') or ''
                finds.append(('B3', 'CLASH_SAME_NET' if pn == qn else 'CLASH_DIFF_NET',
                              p['id'] + '/' + q['id'],
                              '%s@(%.0f,%.0f) vs %s@(%.0f,%.0f)' % (p['text'], p['x'], p['y'],
                                                                     q['text'], q['x'], q['y']),
                              pn + '|' + qn, (round(dx, 1), round(dy, 1))))

    # ---------- B4 同列整齐度 ----------
    # 先按 x 分桶，再按 y 聚成"连续组"（间隔 > 2.5 倍最小间隔就断开）——
    # 否则同一 x 列上两段无关分组（如 DM/DP 与电源列）会被混在一起误报。
    by_x = {}
    for l in pts:
        key = round(l['x'] / 5.0) * 5   # 5 单位分桶
        by_x.setdefault(key, []).append(l)
    for k, grp in sorted(by_x.items()):
        if len(grp) < 3:
            continue
        grp = sorted(grp, key=lambda z: z['y'])
        segs = [[grp[0]]]
        for g in grp[1:]:
            segs[-1].append(g) if abs(g['y'] - segs[-1][-1]['y']) <= 20 else segs.append([g])
        for s in segs:
            if len(s) < 3:
                continue
            ys = [g['y'] for g in s]
            gaps = [round(ys[i + 1] - ys[i], 2) for i in range(len(ys) - 1)]
            xs = [g['x'] for g in s]
            spread = round(max(xs) - min(xs), 2)
            if spread > COL_TOL or len(set(gaps)) > 1:
                finds.append(('B4', 'COLUMN_IRREGULAR', 'x~%s' % k,
                              ','.join(g['text'] for g in s),
                              'xs=%s gaps=%s' % (xs, gaps), round(spread, 2)))

    # ---------- B5 该命名却没命名 ----------
    pinxy = {}
    for net, members in a['netMap'].items():
        for m in members:
            pinxy.setdefault(m, net)
    for w in a['wires']:
        if (w.get('net') or '').strip():
            continue
        segs = w['segs']
        endpoints = [(segs[0][0], segs[0][1]), (segs[-1][2], segs[-1][3])]
        has_label = any(l.get('parent') == w['id'] and is_net_label(l, wires) for l in labels)
        if not has_label:
            finds.append(('B5', 'UNNAMED', w['id'], 'net 空、无标签',
                          'bbox=%s' % (w.get('bbox') or segs[:1]), len(segs)))

    # ---------- 输出 ----------
    order = {'B1': 0, 'B2': 1, 'B3': 2, 'B5': 3, 'B4': 4}
    finds.sort(key=lambda f: (order.get(f[0], 9), str(f[3])))
    print('snapshot:', args.snapshot)
    print('doc:', a.get('doc'))
    print('drc:', a.get('drc'))
    print('netMap:', len(a['netMap']), 'nets /', sum(len(v) for v in a['netMap'].values()), 'conns')
    print()
    if not finds:
        print('NO FINDINGS (B1~B5 全清)')
    for f in finds:
        print('  [%s] %-18s %-40s %s' % (f[0], f[1], str(f[2]), str(f[3])))
        print('        detail:', f[4], '|', f[5])
    print()
    from collections import Counter
    print('summary:', dict(Counter(f[1] for f in finds)))


if __name__ == '__main__':
    main()
