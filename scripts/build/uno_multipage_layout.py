# -*- coding: utf-8 -*-
"""UNO R3 多图页 + 功能元件簇重排（第二版：以「分区分簇」为目的）

背景（用户反馈 2026-12-18）：
  - 框不是把簇紧紧围住，而是用来把不同元件簇区分开——单页挤 8 个框必然占满整页、框间缝隙极小
  - 解法：把功能簇拆到多个图页（P1 USB与串口 / P2 电源与复位指示 / P3 主控与晶振排针），
    每页只负责一部分功能，簇有更大空间：器件更分散、桩线更长（40 → L）

输入: design/uno-cluster-plan.json（旧布局、137 桩线）、design/uno-probeD.json（符号几何）、
      design/uno-mp-state.json（三页的 pageUuid / 对象 id）
输出: design/uno-multipage-plan.json, scripts/build/uno-mp-apply-p*.js
"""
import json, itertools, copy

ROOT = 'D:/666Workplace/LCEDA-Pro/'
GEO = json.load(open(ROOT + 'design/uno-probeD.json', encoding='utf-8'))
GEO = GEO.get('value', GEO)['devs']
OLD = json.load(open(ROOT + 'design/uno-cluster-plan.json', encoding='utf-8'))
STATE = json.load(open(ROOT + 'design/uno-mp-state.json', encoding='utf-8'))['value']

L = 60          # 新桩线长度（旧 40；+50%：相连元件的引出走线适当变长）
PAD = 34        # 簇框内边距（旧 14→18；扩大到 34：框是分区边界，不是紧身衣）

# ---------------- 基础几何 ----------------
ref_key = {
    'J1': 'TYPEC', 'U2': 'U_USB', 'R1': 'R_22R', 'R2': 'R_22R', 'R3': 'R_5K1', 'R4': 'R_5K1',
    'D1': 'D_SS14', 'U3': 'U_LDO', 'C6': 'C_10U', 'C7': 'C_10U', 'C1': 'C_100N', 'C2': 'C_100N',
    'C8': 'C_100N', 'C9': 'C_100N', 'Y1': 'XTAL', 'C3': 'C_22P', 'C4': 'C_22P', 'R5': 'R_10K',
    'C5': 'C_100N', 'SW1': 'SW', 'LED1': 'LED_G', 'R6': 'R_1K', 'LED2': 'LED_Y', 'R7': 'R_1K',
    'U1': 'U_MCU', 'J2': 'HDR_8', 'J3': 'HDR_6', 'J4': 'HDR_8', 'J5': 'HDR_10', 'J6': 'HDR_2X3',
}
old_comp = {c['ref']: (c['x'], c['y'], c['cluster']) for c in OLD['components']}
old_stubs = OLD['stubs']
assert len(old_comp) == 30 and len(old_stubs) == 137

LB = 14
geom = {}
for ref, key in ref_key.items():
    g = GEO[key]
    b = g['bbox']
    body = [b['minX'], b['minY'], b['maxX'], b['maxY']]
    bands = [
        [b['minX'], b['maxY'] + 2, b['maxX'], b['maxY'] + 2 + 12],
        [b['minX'], b['minY'] - 2 - 12, b['maxX'], b['minY'] - 2],
    ]
    ox, oy, _cl = old_comp[ref]
    st = []
    fp = list(body)
    for bb in bands:
        fp[0] = min(fp[0], bb[0]); fp[1] = min(fp[1], bb[1]); fp[2] = max(fp[2], bb[2]); fp[3] = max(fp[3], bb[3])
    for s in old_stubs:
        if s['ref'] != ref:
            continue
        px, py = s['x1'] - ox, s['y1'] - oy
        dx, dy = (s['x2'] - s['x1']) / 40.0, (s['y2'] - s['y1']) / 40.0
        assert abs(abs(dx) + abs(dy) - 1) < 1e-6, (ref, s)
        ex, ey = px + dx * L, py + dy * L
        st.append({'pin': s['pin'], 'net': s['net'], 'px': px, 'py': py, 'ex': ex, 'ey': ey, 'dx': dx, 'dy': dy})
        fp[0] = min(fp[0], px, ex); fp[1] = min(fp[1], py, ey)
        fp[2] = max(fp[2], px, ex); fp[3] = max(fp[3], py, ey)
    geom[ref] = {'body': body, 'bands': bands, 'stubs': st, 'fp': fp}

# ---------------- 簇定义（新树 + 加大间距） ----------------
CLUSTERS = [
    {'id': 1, 'name': 'USB-C 输入', 'members': ['J1', 'R1', 'R2', 'R3', 'R4'],
     'tree': ('row', ['J1', ('col', ['R1', 'R2', 'R3', 'R4'], 26)], 42),
     'title': '1  USB-C 输入 · J1'},
    {'id': 2, 'name': 'CH340C USB-UART', 'members': ['U2', 'C1', 'C6'],
     'tree': ('col', ['U2', 'C1', 'C6'], 30),
     'title': '2  CH340C USB-UART · U2'},
    {'id': 3, 'name': '5V / 3.3V 电源', 'members': ['U3', 'D1', 'C7'],
     'tree': ('col', ['U3', 'D1', 'C7'], 30),
     'title': '3  5V / 3.3V 电源 · U3'},
    {'id': 4, 'name': '复位电路', 'members': ['SW1', 'R5', 'C5'],
     'tree': ('col', ['SW1', 'R5', 'C5'], 28),
     'title': '4  复位电路 · SW1'},
    {'id': 5, 'name': '状态指示', 'members': ['LED1', 'R6', 'LED2', 'R7'],
     'tree': ('row', [('col', ['LED1', 'R6'], 28), ('col', ['LED2', 'R7'], 28)], 40),
     'title': '5  状态指示 · LED'},
    {'id': 6, 'name': '16MHz 晶振', 'members': ['C3', 'Y1', 'C4'],
     'tree': ('col', ['C3', 'Y1', 'C4'], 24),
     'title': '6  16MHz 晶振 Y1'},
    {'id': 7, 'name': 'ATmega328P-AU 主控', 'members': ['U1', 'C2', 'C8', 'C9'],
     'tree': ('col', ['U1', ('row', ['C2', 'C8', 'C9'], 28)], 26),
     'title': '7  ATmega328P-AU 主控 U1'},
    {'id': 8, 'name': 'UNO R3 排针', 'members': ['J2', 'J3', 'J4', 'J5', 'J6'],
     'tree': ('col', [('row', ['J2', 'J3', 'J4', 'J5'], 22), 'J6'], 22),
     'title': '8  UNO R3 排针 · J2-J6'},
]
allm = [m for c in CLUSTERS for m in c['members']]
assert sorted(allm) == sorted(geom.keys())
by_id = {c['id']: c for c in CLUSTERS}


def layout_node(node):
    if isinstance(node, str):
        return {node: (0.0, 0.0)}, list(map(float, geom[node]['fp']))
    kind, children, gap = node
    parts = [layout_node(ch) for ch in children]
    if kind == 'col':
        total_h = sum(p[1][3] - p[1][1] for p in parts) + gap * (len(parts) - 1)
        max_w = max(p[1][2] - p[1][0] for p in parts)
        pos = {}
        cursor_top = total_h
        x0s, y0s, x1s, y1s = [], [], [], []
        for (ppos, pb) in parts:
            pw = pb[2] - pb[0]
            dx = (max_w - pw) / 2.0 - pb[0]
            dy = cursor_top - pb[3]
            for r, (cx, cy) in ppos.items():
                pos[r] = (cx + dx, cy + dy)
            x0s.append(pb[0] + dx); y0s.append(pb[1] + dy); x1s.append(pb[2] + dx); y1s.append(pb[3] + dy)
            cursor_top -= (pb[3] - pb[1]) + gap
        return pos, [min(x0s), min(y0s), max(x1s), max(y1s)]
    elif kind == 'row':
        total_w = sum(p[1][2] - p[1][0] for p in parts) + gap * (len(parts) - 1)
        max_h = max(p[1][3] - p[1][1] for p in parts)
        pos = {}
        cursor_left = 0.0
        x0s, y0s, x1s, y1s = [], [], [], []
        for (ppos, pb) in parts:
            pw, ph = pb[2] - pb[0], pb[3] - pb[1]
            dx = cursor_left - pb[0]
            dy = (max_h - ph) / 2.0 - pb[1]
            for r, (cx, cy) in ppos.items():
                pos[r] = (cx + dx, cy + dy)
            x0s.append(pb[0] + dx); y0s.append(pb[1] + dy); x1s.append(pb[2] + dx); y1s.append(pb[3] + dy)
            cursor_left += pw + gap
        return pos, [min(x0s), min(y0s), max(x1s), max(y1s)]
    raise ValueError(kind)


for c in CLUSTERS:
    pos, bb = layout_node(c['tree'])
    c['size'] = (bb[2] - bb[0], bb[3] - bb[1])
    c['local'] = {r: (x - bb[0], y - bb[1]) for r, (x, y) in pos.items()}
    print('cluster %d %-22s size %.1f x %.1f  (box %.1f x %.1f)' % (
        c['id'], c['name'], c['size'][0], c['size'][1], c['size'][0] + 2 * PAD, c['size'][1] + 2 * PAD))

# ---------------- 每页排布 ----------------
PAGES_META = [
    {'tag': 'P1', 'clusters': [1, 2],
     'title': 'Arduino UNO R3 最小系统板 · P1  USB 输入与 CH340C 串口'},
    {'tag': 'P2', 'clusters': [3, 4, 5],
     'title': 'Arduino UNO R3 最小系统板 · P2  电源 / 复位 / 状态指示'},
    {'tag': 'P3', 'clusters': [6, 7, 8],
     'title': 'Arduino UNO R3 最小系统板 · P3  ATmega328P 主控 / 晶振 / 排针'},
]
PAGE_CENTER_X = 585.0
PAGE_CENTER_Y = 405.0
GAP_P1 = 150.0
GAP_P2 = 85.0
GAP_P3_TOP = 105.0
GAP_P3_ROWS = 52.0


def box_of(c, pos_xy):
    """由器件绝对坐标算簇框（含 PAD）与 footprint 并集"""
    x0 = min(pos_xy[r][0] + geom[r]['fp'][0] for r in c['members'])
    y0 = min(pos_xy[r][1] + geom[r]['fp'][1] for r in c['members'])
    x1 = max(pos_xy[r][0] + geom[r]['fp'][2] for r in c['members'])
    y1 = max(pos_xy[r][1] + geom[r]['fp'][3] for r in c['members'])
    return [x0 - PAD, y0 - PAD, x1 + PAD, y1 + PAD]


def place_cluster(c, box_x0, box_y0, box_w, box_h):
    """把簇布局放到指定框 [x0,y0,x0+w,y0+h]（左下角原点），返回 comps {ref:(x,y)}（未 snap）"""
    pos = {}
    for r, (lx, ly) in c['local'].items():
        pos[r] = [box_x0 + PAD + lx, box_y0 + PAD + ly]
    return pos


def snap10(pos):
    return {r: [int(round(v[0] / 10.0)) * 10, int(round(v[1] / 10.0)) * 10] for r, v in pos.items()}


# ---------------- 副本位号映射（copySchematicPage 自动重编号） ----------------
p1_by_xy = {(c['x'], c['y']): c['des'] for c in STATE['P1']['comps'] if c.get('des')}
assert len(p1_by_xy) == 30
for tag in ('P2', 'P3'):
    seen = set()
    for c in STATE[tag]['comps']:
        if not c.get('des'):
            continue
        key = (c['x'], c['y'])
        assert key in p1_by_xy, (tag, c)
        c['orig_des'] = p1_by_xy[key]
        assert c['orig_des'] not in seen, (tag, c['orig_des'])
        seen.add(c['orig_des'])
    assert len(seen) == 30

page_results = {}
for pm in PAGES_META:
    tag = pm['tag']
    cl = [by_id[i] for i in pm['clusters']]
    comp_pos = {}
    if tag in ('P1', 'P2'):
        gap = GAP_P1 if tag == 'P1' else GAP_P2
        ws = [c['size'][0] + 2 * PAD for c in cl]
        hs = [c['size'][1] + 2 * PAD for c in cl]
        total_w = sum(ws) + gap * (len(cl) - 1)
        x = PAGE_CENTER_X - total_w / 2.0
        for c, w_, h_ in zip(cl, ws, hs):
            y0 = PAGE_CENTER_Y - h_ / 2.0
            for r, p in place_cluster(c, x, y0, w_, h_).items():
                comp_pos[r] = p
            c['_box'] = [x, y0, x + w_, y0 + h_]
            x += w_ + gap
    else:
        # P3: 上排 C6(左) + C7(右)，下排 C8 居中
        c6, c7, c8 = by_id[6], by_id[7], by_id[8]
        w6, h6 = c6['size'][0] + 2 * PAD, c6['size'][1] + 2 * PAD
        w7, h7 = c7['size'][0] + 2 * PAD, c7['size'][1] + 2 * PAD
        w8, h8 = c8['size'][0] + 2 * PAD, c8['size'][1] + 2 * PAD
        top_h = max(h6, h7)
        total_w = w6 + GAP_P3_TOP + w7
        x0 = PAGE_CENTER_X - total_w / 2.0
        x6 = x0
        x7 = x0 + w6 + GAP_P3_TOP
        # 垂直：以 PAGE_CENTER_Y 为整块中心
        total_h = top_h + GAP_P3_ROWS + h8
        block_bottom = PAGE_CENTER_Y - total_h / 2.0
        y8 = block_bottom
        top_bottom = y8 + h8 + GAP_P3_ROWS
        y6 = top_bottom + (top_h - h6) / 2.0
        y7 = top_bottom + (top_h - h7) / 2.0
        for c, x, y0, w_, h_ in [(c6, x6, y6, w6, h6), (c7, x7, y7, w7, h7), (c8, PAGE_CENTER_X - w8 / 2.0, y8, w8, h8)]:
            for r, p in place_cluster(c, x, y0, w_, h_).items():
                comp_pos[r] = p
            c['_box'] = [x, y0, x + w_, y0 + h_]

    # snap 器件到 10 栅格，再按 snapped 重算框，然后整页平移（10 的倍数）居中
    comp_pos = snap10(comp_pos)
    boxes = {}
    for c in cl:
        xy = {r: comp_pos[r] for r in c['members']}
        boxes[c['id']] = box_of(c, xy)
    allb = list(boxes.values())
    minx = min(b[0] for b in allb); maxx = max(b[2] for b in allb)
    miny = min(b[1] for b in allb); maxy = max(b[3] for b in allb)
    dx = int(round((PAGE_CENTER_X - (minx + maxx) / 2.0) / 10.0)) * 10
    dy = int(round((PAGE_CENTER_Y - (miny + maxy) / 2.0) / 10.0)) * 10
    for r in list(comp_pos.keys()):
        comp_pos[r] = [comp_pos[r][0] + dx, comp_pos[r][1] + dy]
    for c in cl:
        xy = {r: comp_pos[r] for r in c['members']}
        boxes[c['id']] = box_of(c, xy)
        c['final'] = xy
        c['box'] = boxes[c['id']]
        c['title_xy'] = [round(c['box'][0] + 8, 1), round(c['box'][3] + 4, 1)]
    page_results[tag] = {'clusters': [c['id'] for c in cl], 'comp_pos': comp_pos, 'boxes': boxes}
    print('\n%s  (shift %+d,%+d)' % (tag, dx, dy))
    for c in cl:
        b = c['box']
        print('  cluster %d box [%.1f, %.1f, %.1f, %.1f]  %.1f x %.1f  title@%s' % (c['id'], b[0], b[1], b[2], b[3], b[2] - b[0], b[3] - b[1], c['title_xy']))
    print('  page bounds: x %.1f..%.1f  y %.1f..%.1f' % (min(b[0] for b in boxes.values()), max(b[2] for b in boxes.values()), min(b[1] for b in boxes.values()), max(b[3] for b in boxes.values())))

# ---------------- 构建每页 stubs ----------------
for pm in PAGES_META:
    tag = pm['tag']
    res = page_results[tag]
    res['stubs'] = []
    for cid in res['clusters']:
        c = by_id[cid]
        for ref in c['members']:
            x, y = res['comp_pos'][ref]
            for s in geom[ref]['stubs']:
                res['stubs'].append({
                    'ref': ref, 'pin': s['pin'], 'net': s['net'],
                    'x1': round(x + s['px'], 1), 'y1': round(y + s['py'], 1),
                    'x2': round(x + s['ex'], 1), 'y2': round(y + s['ey'], 1),
                    'cluster': cid,
                })
    print('%s stubs: %d' % (tag, len(res['stubs'])))
assert sum(len(page_results[t]['stubs']) for t in page_results) == 137

# ---------------- 离线校验（逐页） ----------------
def rect_overlap(a, b, pad=0):
    return a[0] + pad < b[2] and b[0] + pad < a[2] and a[1] + pad < b[3] and b[1] + pad < a[3]


issues = []
for pm in PAGES_META:
    tag = pm['tag']
    res = page_results[tag]
    cl = [by_id[i] for i in res['clusters']]
    comp_pos = res['comp_pos']
    members = [r for c in cl for r in c['members']]
    # bodies / fp
    body = {r: [comp_pos[r][0] + geom[r]['body'][0], comp_pos[r][1] + geom[r]['body'][1],
                 comp_pos[r][0] + geom[r]['body'][2], comp_pos[r][1] + geom[r]['body'][3]] for r in members}
    fp = {r: [comp_pos[r][0] + geom[r]['fp'][0], comp_pos[r][1] + geom[r]['fp'][1],
              comp_pos[r][0] + geom[r]['fp'][2], comp_pos[r][1] + geom[r]['fp'][3]] for r in members}
    for a, b in itertools.combinations(members, 2):
        if rect_overlap(body[a], body[b], 8):
            issues.append('%s BODY_OVERLAP %s %s' % (tag, a, b))
        if rect_overlap(fp[a], fp[b], 4):
            issues.append('%s FP_OVERLAP %s %s' % (tag, a, b))
    stubs = res['stubs']

    def seg_hits_rect(s, r, pad=1):
        x1, y1, x2, y2 = s['x1'], s['y1'], s['x2'], s['y2']
        if y1 == y2:
            return (r[1] + pad < y1 < r[3] - pad) and (min(x1, x2) < r[2] - pad) and (max(x1, x2) > r[0] + pad)
        if x1 == x2:
            return (r[0] + pad < x1 < r[2] - pad) and (min(y1, y2) < r[3] - pad) and (max(y1, y2) > r[1] + pad)
        return False
    for s in stubs:
        for r, b in body.items():
            if r != s['ref'] and seg_hits_rect(s, b):
                issues.append('%s STUB_IN_BODY %s.%s -> %s' % (tag, s['ref'], s['pin'], r))
    for a, b in itertools.combinations(stubs, 2):
        ah = a['y1'] == a['y2']; bh = b['y1'] == b['y2']
        if ah and bh and a['y1'] == b['y1']:
            if max(min(a['x1'], a['x2']), min(b['x1'], b['x2'])) < min(max(a['x1'], a['x2']), max(b['x1'], b['x2'])):
                issues.append('%s STUB_COLLINEAR_H %s.%s %s.%s' % (tag, a['ref'], a['pin'], b['ref'], b['pin']))
        if (not ah) and (not bh) and a['x1'] == b['x1']:
            if max(min(a['y1'], a['y2']), min(b['y1'], b['y2'])) < min(max(a['y1'], a['y2']), max(b['y1'], b['y2'])):
                issues.append('%s STUB_COLLINEAR_V %s.%s %s.%s' % (tag, a['ref'], a['pin'], b['ref'], b['pin']))
        if ah != bh:
            h, v = (a, b) if ah else (b, a)
            x = min(v['x1'], v['x2']); y = min(h['y1'], h['y2'])
            if min(h['x1'], h['x2']) < x < max(h['x1'], h['x2']) and min(v['y1'], v['y2']) < y < max(v['y1'], v['y2']):
                issues.append('%s STUB_CROSS %s.%s x %s.%s' % (tag, a['ref'], a['pin'], b['ref'], b['pin']))
        for p in [(a['x1'], a['y1']), (a['x2'], a['y2'])]:
            for q in [(b['x1'], b['y1']), (b['x2'], b['y2'])]:
                if p == q:
                    issues.append('%s STUB_ENDPOINT_COINCIDE %s.%s %s.%s' % (tag, a['ref'], a['pin'], b['ref'], b['pin']))
    # 端点落其他引脚
    pins = []
    for r in members:
        x, y = comp_pos[r]
        for s in geom[r]['stubs']:
            pins.append((round(x + s['px'], 1), round(y + s['py'], 1), r + '.' + s['pin']))
    for s in stubs:
        for (px, py, nm) in pins:
            if nm.rsplit('.', 1)[0] != s['ref'] and ((s['x1'], s['y1']) == (px, py) or (s['x2'], s['y2']) == (px, py)):
                issues.append('%s STUB_ON_PIN %s.%s -> %s' % (tag, s['ref'], s['pin'], nm))
    for a, b in itertools.combinations(pins, 2):
        if abs(a[0] - b[0]) <= 0.01 and abs(a[1] - b[1]) <= 0.01:
            issues.append('%s PIN_COINCIDE %s %s' % (tag, a[2], b[2]))
    labs = []
    for s in stubs:
        labs.append((round((s['x1'] + s['x2']) / 2, 1), round((s['y1'] + s['y2']) / 2, 1), s['ref'] + '.' + s['pin'] + '(' + s['net'] + ')'))
    for a, b in itertools.combinations(labs, 2):
        if abs(a[0] - b[0]) <= 0.01 and abs(a[1] - b[1]) <= 0.01:
            issues.append('%s LABEL_COINCIDE %s %s' % (tag, a[2], b[2]))
    for p in pins:
        for l in labs:
            if abs(p[0] - l[0]) <= 0.01 and abs(p[1] - l[1]) <= 0.01:
                issues.append('%s LABEL_ON_PIN %s %s' % (tag, l[2], p[2]))
    # 框
    for c in cl:
        b = c['box']
        if b[0] < 20 or b[1] < 60 or b[2] > 1150 or b[3] > 745:
            issues.append('%s BOX_OUT_OF_PAGE c%d %s' % (tag, c['id'], b))
        for r in c['members']:
            f = fp[r]
            if not (f[0] >= b[0] + 4 and f[1] >= b[1] + 4 and f[2] <= b[2] - 4 and f[3] <= b[3] - 4):
                issues.append('%s BOX_NOT_CONTAIN c%d %s' % (tag, c['id'], r))
        for r in members:
            if r in c['members']:
                continue
            if rect_overlap(fp[r], b, 0):
                issues.append('%s FOREIGN_IN_BOX c%d %s' % (tag, c['id'], r))
    for a, b in itertools.combinations(cl, 2):
        if rect_overlap(a['box'], b['box'], 0):
            issues.append('%s BOX_OVERLAP c%d c%d' % (tag, a['id'], b['id']))
    # 标题不压其他框/本体/页边/页眉
    for c in cl:
        tx, ty = c['title_xy']
        approx_w = sum(14.0 if ord(ch) > 0x2E80 else 8.0 for ch in c['title'])
        tr = [tx, ty, tx + approx_w, ty + 16]
        if tr[2] > 1150 or tr[3] > 768:
            issues.append('%s TITLE_OUT c%d %s' % (tag, c['id'], tr))
        for r, b in body.items():
            if rect_overlap(tr, b, 0):
                issues.append('%s TITLE_ON_BODY c%d %s' % (tag, c['id'], r))
        for c2 in cl:
            if c2 is not c and rect_overlap(tr, c2['box'], 0):
                issues.append('%s TITLE_ON_BOX c%d c%d' % (tag, c['id'], c2['id']))
    # 页眉标题（main text at 30,795, font18, bold）与簇标题/框不重叠
    pm_title = [30, 795, 30 + sum(18.0 if ord(ch) > 0x2E80 else 9.0 for ch in next(p for p in PAGES_META if p['tag'] == tag)['title']), 795 + 20]
    for c in cl:
        if rect_overlap(pm_title, c['box'], 0):
            issues.append('%s HEADER_ON_BOX c%d' % (tag, c['id']))
    # 框间距报告
    gaps = []
    for a, b in itertools.combinations(cl, 2):
        ba, bb = a['box'], b['box']
        gx = max(bb[0] - ba[2], ba[0] - bb[2])
        gy = max(bb[1] - ba[3], ba[1] - bb[3])
        gaps.append((a['id'], b['id'], round(gx, 1), round(gy, 1)))
    print('%s 框间距 (id,id,dx,dy): %s' % (tag, gaps))

print('\nissues:', len(issues))
for i in issues[:60]:
    print(' ', i)

# ---------------- 输出 plan ----------------
plan = {'meta': {'stub_length': L, 'pad': PAD, 'page_center': [PAGE_CENTER_X, PAGE_CENTER_Y]}, 'pages': []}
for pm in PAGES_META:
    tag = pm['tag']
    res = page_results[tag]
    st_uuid = STATE[tag]['uuid']
    plan['pages'].append({
        'tag': tag, 'uuid': st_uuid, 'page_title': pm['title'],
        'clusters': [{
            'id': cid, 'name': by_id[cid]['name'], 'title': by_id[cid]['title'],
            'members': by_id[cid]['members'], 'box': by_id[cid]['box'], 'title_xy': by_id[cid]['title_xy'],
        } for cid in res['clusters']],
        'components': [{'ref': r, 'x': res['comp_pos'][r][0], 'y': res['comp_pos'][r][1]} for r in sorted(res['comp_pos'])],
        'stubs': res['stubs'],
    })
json.dump(plan, open(ROOT + 'design/uno-multipage-plan.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

# ---------------- 生成每页 apply 脚本 ----------------
PAGE_NAMES = {'P1': 'USB与串口', 'P2': 'USB与串口_2', 'P3': 'USB与串口_1'}

for pm in PAGES_META:
    tag = pm['tag']
    res = page_results[tag]
    st = STATE[tag]
    cl = [by_id[i] for i in res['clusters']]
    keep = set(r for c in cl for r in c['members'])
    # 要删的器件：页内 31 个里，无位号的图框保留；30 个器件里不在 keep 的删
    del_comp_ids = []
    for c in st['comps']:
        des = c.get('des')
        if not des:
            continue
        orig = c.get('orig_des', des)
        if orig not in keep:
            del_comp_ids.append(c['id'])
    keep_comp_ids = {c.get('orig_des', c.get('des')): c['id'] for c in st['comps'] if c.get('des')}
    cur_des_by_orig = {c.get('orig_des', c.get('des')): c.get('des') for c in st['comps'] if c.get('des')}
    moves = []
    for r in sorted(keep):
        m = {'id': keep_comp_ids[r], 'ref': r, 'x': res['comp_pos'][r][0], 'y': res['comp_pos'][r][1]}
        if cur_des_by_orig[r] != r:
            m['ren'] = r
        moves.append(m)
    # texts: 找主标题（含 Arduino UNO R3）与各簇标题
    main_text = [t for t in st['texts'] if 'Arduino UNO R3' in t['content']]
    assert len(main_text) == 1, len(main_text)
    text_mod = [{'id': main_text[0]['id'], 'content': pm['title'], 'x': 30, 'y': 795}]
    keep_text_ids = {main_text[0]['id']}
    for c in cl:
        # 找对应簇标题：按原内容前缀编号（"1  "等）
        pref = str(c['id']) + '  '
        cand = [t for t in st['texts'] if t['content'].startswith(pref)]
        assert len(cand) == 1, (tag, c['id'], [t['content'] for t in st['texts']])
        t = cand[0]
        text_mod.append({'id': t['id'], 'content': c['title'], 'x': c['title_xy'][0], 'y': c['title_xy'][1]})
        keep_text_ids.add(t['id'])
    text_del = [t['id'] for t in st['texts'] if t['id'] not in keep_text_ids]
    rect_ids = [r['id'] for r in st['rects']]
    rect_new = [{'x': round(c['box'][0], 1), 'y': round(c['box'][3], 1), 'w': round(c['box'][2] - c['box'][0], 1), 'h': round(c['box'][3] - c['box'][1], 1)} for c in cl]
    stubs = [[s['ref'], s['pin'], s['net'], s['x1'], s['y1'], s['x2'], s['y2']] for s in res['stubs']]

    js = """// 自动生成：UNO R3 多图页重排 %(tag)s（%(page)s）
// 步骤：删旧线/旧框/无关标题/无关器件 → 移动保留器件 → 改标题 → 建框 → 重建桩线 → save
const PAGE_UUID = '%(uuid)s';
const DEL_COMPS = %(del_comps)s;
const MOVES = %(moves)s;
const DEL_TEXTS = %(del_texts)s;
const MOD_TEXTS = %(mod_texts)s;
const DEL_RECTS = %(del_rects)s;
const NEW_RECTS = %(new_rects)s;
const STUBS = %(stubs)s;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const out = { tag: '%(tag)s', steps: [] };
try {
  const op = await eda.dmt_EditorControl.openDocument(PAGE_UUID).catch((e) => 'ERR ' + String(e).slice(0, 80));
  const rd = await eda.dmt_EditorControl.waitForDocumentReady(PAGE_UUID, 20000).catch((e) => 'ERR ' + String(e).slice(0, 80));
  await sleep(1200);
  const cur = await eda.dmt_Schematic.getCurrentSchematicPageInfo();
  out.page = cur && cur.name; out.open = op; out.ready = rd;
  // 1) 删旧导线
  const ws = (await eda.sch_PrimitiveWire.getAll()) || [];
  const wids = ws.map((w) => w.primitiveId);
  out.wireIds = wids.length;
  if (wids.length) out.wireDel = await eda.sch_PrimitiveWire.delete(wids).catch((e) => 'ERR ' + String(e).slice(0, 80));
  await sleep(900);
  out.wiresAfterDel = ((await eda.sch_PrimitiveWire.getAll()) || []).length;
  // 2) 删旧框
  if (DEL_RECTS.length) out.rectDel = await eda.sch_PrimitiveRectangle.delete(DEL_RECTS).catch((e) => 'ERR ' + String(e).slice(0, 80));
  await sleep(500);
  out.rectsAfterDel = ((await eda.sch_PrimitiveRectangle.getAll()) || []).length;
  // 3) 删无关标题
  if (DEL_TEXTS.length) out.textDel = await eda.sch_PrimitiveText.delete(DEL_TEXTS).catch((e) => 'ERR ' + String(e).slice(0, 80));
  await sleep(500);
  out.textsAfterDel = ((await eda.sch_PrimitiveText.getAll()) || []).length;
  // 4) 删无关器件
  if (DEL_COMPS.length) out.compDel = await eda.sch_PrimitiveComponent.delete(DEL_COMPS).catch((e) => 'ERR ' + String(e).slice(0, 80));
  await sleep(1000);
  const csAfter = (await eda.sch_PrimitiveComponent.getAll()) || [];
  out.compsAfterDel = csAfter.length;
  out.leftDes = csAfter.map((c) => { try { return c.getState_Designator(); } catch (e) { return null; } });
  // 5) 移动保留器件
  out.moved = 0; out.moveErr = [];
  for (let i = 0; i < MOVES.length; i++) {
    const m = MOVES[i];
    try {
      const opt = { x: m.x, y: m.y };
      if (m.ren) opt.designator = m.ren;
      const r = await eda.sch_PrimitiveComponent.modify(m.id, opt);
      if (r) out.moved++; else out.moveErr.push([m.ref, String(r).slice(0, 60)]);
    } catch (e) { out.moveErr.push([m.ref, String(e).slice(0, 80)]); }
    if (i %% 5 === 4) await sleep(90);
  }
  await sleep(800);
  // 6) 改标题
  out.textMod = 0; out.textErr = [];
  for (const t of MOD_TEXTS) {
    try {
      const r = await eda.sch_PrimitiveText.modify(t.id, { x: t.x, y: t.y, content: t.content });
      if (r) out.textMod++; else out.textErr.push([t.content, String(r).slice(0, 60)]);
    } catch (e) { out.textErr.push([t.content, String(e).slice(0, 80)]); }
    await sleep(120);
  }
  // 7) 建框
  out.rects = 0; out.rectErr = [];
  for (const r of NEW_RECTS) {
    try {
      const ret = await eda.sch_PrimitiveRectangle.create(r.x, r.y, r.w, r.h, 6, 0, '#FFA500', 'none', 2, null, null);
      if (ret) out.rects++;
    } catch (e) { out.rectErr.push(String(e).slice(0, 100)); }
    await sleep(150);
  }
  // 8) 建桩线
  out.created = 0; out.stubErr = [];
  for (let i = 0; i < STUBS.length; i++) {
    const [ref, pin, net, x1, y1, x2, y2] = STUBS[i];
    try {
      const w = await eda.sch_PrimitiveWire.create([[x1, y1, x2, y2]], net);
      if (w && w.primitiveId) out.created++;
      else out.stubErr.push([ref, pin, net, 'ret']);
    } catch (e) { out.stubErr.push([ref, pin, net, String(e).slice(0, 100)]); }
    if (i %% 15 === 14) await sleep(100);
  }
  await sleep(1200);
  out.wiresAfter = ((await eda.sch_PrimitiveWire.getAll()) || []).length;
  out.rectsAfter = ((await eda.sch_PrimitiveRectangle.getAll()) || []).length;
  out.textsAfter = ((await eda.sch_PrimitiveText.getAll()) || []).length;
  out.compsAfter = ((await eda.sch_PrimitiveComponent.getAll()) || []).length;
  const drc = await eda.sch_Drc.check(true, false, true).catch((e) => 'ERR ' + String(e).slice(0, 80));
  out.drcN = Array.isArray(drc) ? drc.length : String(drc).slice(0, 80);
  out.drcHead = Array.isArray(drc) ? drc.slice(0, 8).map((e) => e.type + ':' + (e.rule || '')) : [];
  out.save = await eda.sch_Document.save().catch((e) => 'ERR ' + String(e).slice(0, 80));
} catch (e) { out.err = String((e && e.stack) || e).slice(0, 400); }
return out;
""" % {
        'tag': tag, 'page': PAGE_NAMES[tag], 'uuid': st['uuid'],
        'del_comps': json.dumps(del_comp_ids),
        'moves': json.dumps(moves, ensure_ascii=False),
        'del_texts': json.dumps(text_del),
        'mod_texts': json.dumps(text_mod, ensure_ascii=False),
        'del_rects': json.dumps(rect_ids),
        'new_rects': json.dumps(rect_new),
        'stubs': json.dumps(stubs, ensure_ascii=False),
    }
    fn = ROOT + 'scripts/build/uno-mp-apply-%s.js' % tag.lower()
    open(fn, 'w', encoding='utf-8', newline='\n').write(js)
    print('wrote', fn, 'del_comps', len(del_comp_ids), 'moves', len(moves), 'texts mod/del', len(text_mod), len(text_del), 'rects', len(rect_new), 'stubs', len(stubs))
