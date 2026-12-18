# -*- coding: utf-8 -*-
"""为簇内走线网选择网名标签锚点（每个路由组只留 1 个可见标签）
- 候选：该网络导线树的水平段（rot 0）优先，其次竖直段（rot 90）
- 要求：文字框（估算 6/字符 × 12 高，加 2 余量）完全在框内(边距5)，
        不压元件本体/位号值文字带/引脚/保留桩线标签/已放置标签，
        不压异网导线，不压本网其他段（宿主段除外）。
输出：design/uno-route-label-plan-v1.json
"""
import json, math

ROOT = 'D:/666Workplace/LCEDA-Pro/'
PLAN = json.load(open(ROOT + 'design/uno-route-plan-v1.json', encoding='utf-8'))
GEOM = json.load(open(ROOT + 'design/uno-mp-geom-now.json', encoding='utf-8'))['value']['pages']
GEO = json.load(open(ROOT + 'design/uno-probeD.json', encoding='utf-8'))
GEO = GEO.get('value', GEO)['devs']
ref_key = {
    'J1': 'TYPEC', 'U2': 'U_USB', 'R1': 'R_22R', 'R2': 'R_22R', 'R3': 'R_5K1', 'R4': 'R_5K1',
    'D1': 'D_SS14', 'U3': 'U_LDO', 'C6': 'C_10U', 'C7': 'C_10U', 'C1': 'C_100N', 'C2': 'C_100N',
    'C8': 'C_100N', 'C9': 'C_100N', 'Y1': 'XTAL', 'C3': 'C_22P', 'C4': 'C_22P', 'R5': 'R_10K',
    'C5': 'C_100N', 'SW1': 'SW', 'LED1': 'LED_G', 'R6': 'R_1K', 'LED2': 'LED_Y', 'R7': 'R_1K',
    'U1': 'U_MCU', 'J2': 'HDR_8', 'J3': 'HDR_6', 'J4': 'HDR_8', 'J5': 'HDR_10', 'J6': 'HDR_2X3',
}
CHW = 6.0
TH = 12.0
PAD = 2.0


def rect_overlap(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def seg_rect(s, r):
    x1, y1, x2, y2 = s
    if y1 == y2:
        return r[1] < y1 < r[3] and max(min(x1, x2), r[0]) < min(max(x1, x2), r[2])
    else:
        return r[0] < x1 < r[2] and max(min(y1, y2), r[1]) < min(max(y1, y2), r[3])


def seg_rect_dist(s, r):
    # 近似：线段到矩形的最小距离（不相交为 >0）
    x1, y1, x2, y2 = s
    cx = (r[0] + r[2]) / 2; cy = (r[1] + r[3]) / 2
    hw = (r[2] - r[0]) / 2; hh = (r[3] - r[1]) / 2
    if y1 == y2:
        dx = max(r[0] - max(x1, x2), min(x1, x2) - r[2], 0)
        dy = abs(y1 - cy) - hh
        return math.hypot(dx, max(dy, 0)) + max(0, dy)
    else:
        dy = max(r[1] - max(y1, y2), min(y1, y2) - r[3], 0)
        dx = abs(x1 - cx) - hw
        return math.hypot(max(dx, 0), dy) + max(0, dx)


def rect_dist(r1, r2):
    dx = max(r2[0] - r1[2], r1[0] - r2[2], 0)
    dy = max(r2[1] - r1[3], r1[1] - r2[3], 0)
    return math.hypot(dx, dy)


out = {'meta': {'version': 'label-v1', 'chw': CHW, 'th': TH}, 'pages': {}}

for tag, pg in PLAN['pages'].items():
    gp = GEOM[tag]
    comps = {c['des']: c for c in gp['comps'] if c.get('des')}
    page_out = {}
    for cl in pg['clusters']:
        box = cl['box']
        members = [ref for ref, c in comps.items() if box[0] <= c['x'] <= box[2] and box[1] <= c['y'] <= box[3]]
        # 组内原有引脚坐标
        pins = []
        for ref in members:
            for p in comps[ref]['pins']:
                pins.append((p['x'], p['y']))
        # 硬障碍：本体 + 文字带（稍放大）
        hard = []
        for ref in members:
            c = comps[ref]
            b = GEO[ref_key[ref]]['bbox']
            x0 = c['x'] + b['minX']; x1 = c['x'] + b['maxX']
            y0 = c['y'] + b['minY']; y1 = c['y'] + b['maxY']
            hard.append([x0 - 3, y0 - 3, x1 + 3, y1 + 3])
            hard.append([x0 - 6, y1 + 2, x1 + 6, y1 + 16])
            hard.append([x0 - 6, y0 - 16, x1 + 6, y0 - 2])
        # 保留标签框
        for kl in cl['keep_labels']:
            txt = kl['net']
            rot = kl.get('rot') or 0
            w = max(12.0, len(txt) * CHW) + 2 * 3
            h = TH + 6
            if abs((rot % 180) - 90) < 1:
                w, h = h, w
            hard.append([kl['x'] - w / 2, kl['y'] - h / 2, kl['x'] + w / 2, kl['y'] + h / 2])
        allsegs = cl['all_segs']
        placed = []  # (net, rect, anchor, rot, probe)
        # 按候选数量少的先放（约束紧的先）
        order = []
        for rc in cl['route_calls']:
            net = rc['net']
            nsegs = [s['seg'] for s in cl['route_segs'] if s['net'] == net]
            order.append((len(nsegs), net, rc, nsegs))
        order.sort(key=lambda t: (t[0], t[1]))
        for _, net, rc, nsegs in order:
            txt = net
            probe = rc['polylines'][0][0]
            cands = []
            for orient in ('H', 'V'):
                w = max(12.0, len(txt) * CHW)
                h = TH
                if orient == 'V':
                    w, h = h, w
                rot = 0 if orient == 'H' else 90
                for s in nsegs:
                    x1, y1, x2, y2 = s
                    if orient == 'H' and y1 != y2:
                        continue
                    if orient == 'V' and x1 != x2:
                        continue
                    if orient == 'H':
                        lo, hi = min(x1, x2), max(x1, x2)
                        coords = [lo + k * 5.0 for k in range(int((hi - lo) / 5) + 1)]
                        y0 = y1
                        for cx in coords:
                            r = [cx - w / 2 - PAD, y0 - h / 2 - PAD, cx + w / 2 + PAD, y0 + h / 2 + PAD]
                            if r[0] < box[0] + 5 or r[2] > box[2] - 5 or r[1] < box[1] + 5 or r[3] > box[3] - 5:
                                continue
                            cands.append((orient, rot, cx, y0, r))
                    else:
                        lo, hi = min(y1, y2), max(y1, y2)
                        coords = [lo + k * 5.0 for k in range(int((hi - lo) / 5) + 1)]
                        x0 = x1
                        for cy in coords:
                            r = [x0 - w / 2 - PAD, cy - h / 2 - PAD, x0 + w / 2 + PAD, cy + h / 2 + PAD]
                            if r[0] < box[0] + 5 or r[2] > box[2] - 5 or r[1] < box[1] + 5 or r[3] > box[3] - 5:
                                continue
                            cands.append((orient, rot, x0, cy, r))
            best = None
            for orient, rot, cx, cy, r in cands:
                bad = False
                for hr in hard:
                    if rect_overlap(r, hr):
                        bad = True; break
                if bad: continue
                for (px, py) in pins:
                    if r[0] - 1 <= px <= r[2] + 1 and r[1] - 1 <= py <= r[3] + 1:
                        bad = True; break
                if bad: continue
                for (pn, pr, pa, prot, pprobe) in placed:
                    if rect_overlap(r, pr):
                        bad = True; break
                if bad: continue
                # 与异网导线、本网非宿主段冲突
                for s in allsegs:
                    if s['net'] == net:
                        # 允许宿主所在直线段（同 orient 且贯穿锚点）
                        sx1, sy1, sx2, sy2 = s['seg']
                        if orient == 'H' and sy1 == sy2 == cy:
                            continue
                        if orient == 'V' and sx1 == sx2 == cx:
                            continue
                        if seg_rect(s['seg'], r):
                            bad = True; break
                    else:
                        if seg_rect(s['seg'], r):
                            bad = True; break
                if bad: continue
                # 评分：离其他对象越远越好 + 尽量在段中部
                mind = 1e9
                for s in allsegs:
                    if s['net'] == net and ((orient == 'H' and s['seg'][1] == s['seg'][3] == cy) or
                                            (orient == 'V' and s['seg'][0] == s['seg'][2] == cx)):
                        continue
                    mind = min(mind, seg_rect_dist(s['seg'], r))
                for hr in hard:
                    mind = min(mind, rect_dist(r, hr))
                for (pn, pr, pa, prot, pprobe) in placed:
                    mind = min(mind, rect_dist(r, pr))
                score = mind - (0.0 if orient == 'H' else 30.0)
                if best is None or score > best[0]:
                    best = (score, orient, rot, cx, cy, r)
            if best is None:
                print('NO PLACEMENT', tag, cl['cluster'], net)
                page_out.setdefault('labels', []).append({'cluster': cl['cluster'], 'net': net, 'failed': True, 'probe': probe})
                continue
            score, orient, rot, cx, cy, r = best
            placed.append((net, r, (cx, cy), rot, probe))
            print('%s c%d %-8s -> (%s,%s) rot=%s %s score=%.1f' % (tag, cl['cluster'], net, cx, cy, rot, orient, score))
        for (net, r, (cx, cy), rot, probe) in placed:
            page_out.setdefault('labels', []).append({
                'cluster': cl['cluster'], 'net': net, 'x': cx, 'y': cy, 'rot': rot, 'probe': probe,
                'rect': [round(v, 1) for v in r],
            })
    out['pages'][tag] = page_out
json.dump(out, open(ROOT + 'design/uno-route-label-plan-v1.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('written label plan')
