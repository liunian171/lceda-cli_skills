# -*- coding: utf-8 -*-
"""UNO R3 多图页 · 布局 v3（2026-12-18）

用户要求（v3）：
  1. 优化元件簇的位置；
  2. 扩大元件簇的框，使其尽量占满图页；
  3. 修改图页名字（已在状态采集前完成：P1 USB输入与串口 / P2 电源与复位指示 / P3 主控晶振排针）。

做法：
  - 版心 [20,20]-[1150,760]（A4 1170x825，留出页顶标题与页边）；右下角标题栏回避区
    KEEP=[880,20,1150,180]（明细表字段 x>=961, y 57~137，留冗余）；
  - 每个图页按「簇内容包围盒」比例分配版心（列/行），框与框之间留 GAP=30；
    与 KEEP 横向相交的框把下边抬到 180，其他框一直落到版心底边；
  - 簇内器件的相对排布沿用 v2（已验收），整簇平移到所属框中心（10 栅格对齐）；
  - 桩线长度保持 60，随器件整体平移，标签锚点=导线中点仍在框内。

输入: design/uno-probeD.json（符号几何）、design/uno-multipage-plan.json（v2 位置/桩线相对量）、
      design/uno-mp-state-v3.json（当前页/对象 id）
输出: design/uno-multipage-plan-v3.json、scripts/build/uno-mv3-apply-p{1,2,3}.js
"""
import json, itertools, math

ROOT = 'D:/666Workplace/LCEDA-Pro/'
GEO = json.load(open(ROOT + 'design/uno-probeD.json', encoding='utf-8'))
GEO = GEO.get('value', GEO)['devs']
PLAN2 = json.load(open(ROOT + 'design/uno-multipage-plan.json', encoding='utf-8'))
STATE = json.load(open(ROOT + 'design/uno-mp-state-v3.json', encoding='utf-8'))['pages']

X0, X1, Y0, Y1 = 20.0, 1150.0, 20.0, 760.0
GAP = 30.0
KEEP = [880.0, 20.0, 1150.0, 180.0]   # 右下角 A4 标题栏回避区
CLEAR_MIN = 24.0

ref_key = {
    'J1': 'TYPEC', 'U2': 'U_USB', 'R1': 'R_22R', 'R2': 'R_22R', 'R3': 'R_5K1', 'R4': 'R_5K1',
    'D1': 'D_SS14', 'U3': 'U_LDO', 'C6': 'C_10U', 'C7': 'C_10U', 'C1': 'C_100N', 'C2': 'C_100N',
    'C8': 'C_100N', 'C9': 'C_100N', 'Y1': 'XTAL', 'C3': 'C_22P', 'C4': 'C_22P', 'R5': 'R_10K',
    'C5': 'C_100N', 'SW1': 'SW', 'LED1': 'LED_G', 'R6': 'R_1K', 'LED2': 'LED_Y', 'R7': 'R_1K',
    'U1': 'U_MCU', 'J2': 'HDR_8', 'J3': 'HDR_6', 'J4': 'HDR_8', 'J5': 'HDR_10', 'J6': 'HDR_2X3',
}

# ---- v2 绝对位置 + 桩线相对偏移 ----
comp2 = {}
stubrel = {r: [] for r in ref_key}
cluster2 = {c['id']: c for pg in PLAN2['pages'] for c in pg['clusters']}
page2 = {pg['tag']: pg for pg in PLAN2['pages']}
for pg in PLAN2['pages']:
    pg_xy = {c['ref']: (c['x'], c['y']) for c in pg['components']}
    for c in pg['components']:
        comp2[c['ref']] = (float(c['x']), float(c['y']))
    for s in pg['stubs']:
        cx, cy = pg_xy[s['ref']]
        stubrel[s['ref']].append({
            'pin': s['pin'], 'net': s['net'], 'cluster': s['cluster'],
            'ox1': float(s['x1']) - cx, 'oy1': float(s['y1']) - cy,
            'ox2': float(s['x2']) - cx, 'oy2': float(s['y2']) - cy,
        })
assert len(comp2) == 30 and sum(len(v) for v in stubrel.values()) == 137

# ---- 单器件几何（相对锚点）：本体 / 位号值文字带 / 桩线端点 ----
geom = {}
for ref, key in ref_key.items():
    b = GEO[key]['bbox']
    body = [b['minX'], b['minY'], b['maxX'], b['maxY']]
    bands = [
        [b['minX'], b['maxY'] + 2, b['maxX'], b['maxY'] + 14],
        [b['minX'], b['minY'] - 14, b['maxX'], b['minY'] - 2],
    ]
    fp = list(body)
    for bb in bands:
        fp[0] = min(fp[0], bb[0]); fp[1] = min(fp[1], bb[1]); fp[2] = max(fp[2], bb[2]); fp[3] = max(fp[3], bb[3])
    for s in stubrel[ref]:
        fp[0] = min(fp[0], s['ox1'], s['ox2']); fp[1] = min(fp[1], s['oy1'], s['oy2'])
        fp[2] = max(fp[2], s['ox1'], s['ox2']); fp[3] = max(fp[3], s['oy1'], s['oy2'])
    geom[ref] = {'body': body, 'bands': bands, 'fp': [round(v, 3) for v in fp]}

# ---- 簇定义沿用 v2 ----
CLUSTERS = []
for pg in PLAN2['pages']:
    for c in pg['clusters']:
        CLUSTERS.append({
            'id': c['id'], 'name': c['name'], 'members': list(c['members']),
            'title': c['title'], 'page': pg['tag'],
        })
by_id = {c['id']: c for c in CLUSTERS}
assert sorted(r for c in CLUSTERS for r in c['members']) == sorted(ref_key.keys())

# 簇内容在 v2 下的包围盒（相对量：宽高、相对位置的锚点）
cluster_info = {}
for c in CLUSTERS:
    refs = c['members']
    fp = [1e9, 1e9, -1e9, -1e9]
    for r in refs:
        x, y = comp2[r]
        f = geom[r]['fp']
        fp[0] = min(fp[0], x + f[0]); fp[1] = min(fp[1], y + f[1])
        fp[2] = max(fp[2], x + f[2]); fp[3] = max(fp[3], y + f[3])
    cluster_info[c['id']] = {'fp2': fp, 'w': fp[2] - fp[0], 'h': fp[3] - fp[1]}
    print('cluster %d %-22s fp %.1f x %.1f' % (c['id'], c['name'], fp[2] - fp[0], fp[3] - fp[1]))

# ---- 新版心划分（所有边界取 10 的整数倍） ----
def r10(v):
    return int(round(v / 10.0)) * 10

def assign_columns(cids, y_full_bottom, y_top=Y1, keep=KEEP):
    """按簇内容宽度比例切分 X0..X1（列），返回 {cid:[x0,y0,x1,y1]}；
    与 KEEP 横向相交的列，下边抬到 KEEP 顶。"""
    n = len(cids)
    avail = (X1 - X0) - GAP * (n - 1)
    wsum = sum(cluster_info[i]['w'] for i in cids)
    boxes = {}
    x = X0
    for k, cid in enumerate(cids):
        if k < n - 1:
            w = r10(avail * cluster_info[cid]['w'] / wsum)
            x0, x1 = x, x + w
            x = x1 + GAP
        else:
            x0, x1 = x, X1
        y0 = y_full_bottom
        if x0 < keep[2] and x1 > keep[0]:
            y0 = max(y0, keep[3])
        boxes[cid] = [x0, y0, x1, y_top]
    return boxes

boxes = {}
# P1：簇 1 | 簇 2（两列，右列避标题栏）
boxes.update(assign_columns([1, 2], Y0))
# P2：簇 3 | 4 | 5（三列，右列避标题栏）
boxes.update(assign_columns([3, 4, 5], Y0))
# P3：上排 簇6 | 簇7；下排 簇8 通栏但右边界止于 870（避标题栏）
avail_w = (X1 - X0) - GAP
w6 = r10(avail_w * cluster_info[6]['w'] / (cluster_info[6]['w'] + cluster_info[7]['w']))
boxes[6] = [X0, 0, X0 + w6, Y1]            # y 占位，稍后按行高回填
boxes[7] = [X0 + w6 + GAP, 0, X1, Y1]
avail_h = (Y1 - Y0) - GAP
h7 = cluster_info[7]['h']   # 上排最高内容（簇7）
h8 = cluster_info[8]['h']
h_top = r10(avail_h * h7 / (h7 + h8))
h_bot = int(avail_h - h_top)
boxes[6][1], boxes[6][3] = Y0 + h_bot + GAP, Y1
boxes[7][1], boxes[7][3] = Y0 + h_bot + GAP, Y1
boxes[8] = [X0, Y0, 870.0, Y0 + h_bot]

for c in CLUSTERS:
    c['box'] = boxes[c['id']]
    c['title_xy'] = [c['box'][0] + 8, c['box'][3] + 4]

# 每页簇 / 位置
PAGES_META = [
    {'tag': 'P1', 'clusters': [1, 2]},
    {'tag': 'P2', 'clusters': [3, 4, 5]},
    {'tag': 'P3', 'clusters': [6, 7, 8]},
]
assert sum(len(p['clusters']) for p in PAGES_META) == 8

page_results = {}
for pm in PAGES_META:
    tag = pm['tag']
    comp_pos = {}
    for cid in pm['clusters']:
        c = by_id[cid]
        fp2 = cluster_info[cid]['fp2']
        box = c['box']
        cx_box = (box[0] + box[2]) / 2.0
        cy_box = (box[1] + box[3]) / 2.0
        cx_fp = (fp2[0] + fp2[2]) / 2.0
        cy_fp = (fp2[1] + fp2[3]) / 2.0
        dx = float(r10(cx_box - cx_fp))
        dy = float(r10(cy_box - cy_fp))
        c['shift'] = [dx, dy]
        for r in c['members']:
            x, y = comp2[r]
            comp_pos[r] = [x + dx, y + dy]
            assert abs((comp_pos[r][0] / 10.0) - round(comp_pos[r][0] / 10.0)) < 1e-6
            assert abs((comp_pos[r][1] / 10.0) - round(comp_pos[r][1] / 10.0)) < 1e-6
    page_results[tag] = {'clusters': pm['clusters'], 'comp_pos': comp_pos, 'stubs': []}

for pm in PAGES_META:
    tag = pm['tag']
    res = page_results[tag]
    for cid in res['clusters']:
        for ref in by_id[cid]['members']:
            x, y = res['comp_pos'][ref]
            for s in stubrel[ref]:
                res['stubs'].append({
                    'ref': ref, 'pin': s['pin'], 'net': s['net'], 'cluster': cid,
                    'x1': round(x + s['ox1'], 1), 'y1': round(y + s['oy1'], 1),
                    'x2': round(x + s['ox2'], 1), 'y2': round(y + s['oy2'], 1),
                })
    print('%s stubs %d comps %d' % (tag, len(res['stubs']), len(res['comp_pos'])))
assert sum(len(page_results[t]['stubs']) for t in page_results) == 137

# ---------------- 校验 ----------------
def rect_overlap(a, b, pad=0):
    return a[0] + pad < b[2] and b[0] + pad < a[2] and a[1] + pad < b[3] and b[1] + pad < a[3]

issues = []
report = {'pages': {}}
for pm in PAGES_META:
    tag = pm['tag']
    res = page_results[tag]
    cl = [by_id[i] for i in res['clusters']]
    comp_pos = res['comp_pos']
    members = [r for c in cl for r in c['members']]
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
    pins = []
    for r in members:
        x, y = comp_pos[r]
        for s in stubrel[r]:
            pins.append((round(x + s['ox1'], 1), round(y + s['oy1'], 1), r + '.' + s['pin']))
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

    # 框：页内、互不重叠、不碰标题栏回避区、内容在框内且留白充足、无外簇器件
    clear_min_page = 1e9
    cov = 0.0
    for c in cl:
        b = c['box']
        cov += (b[2] - b[0]) * (b[3] - b[1])
        if b[0] < X0 - 0.01 or b[1] < Y0 - 0.01 or b[2] > X1 + 0.01 or b[3] > Y1 + 0.01:
            issues.append('%s BOX_OUT_OF_REGION c%d %s' % (tag, c['id'], b))
        if rect_overlap(b, KEEP, 0):
            issues.append('%s BOX_HITS_TITLEBLOCK c%d %s' % (tag, c['id'], b))
        for r in c['members']:
            f = fp[r]
            margins = [f[0] - b[0], f[1] - b[1], b[2] - f[2], b[3] - f[3]]
            clear_min_page = min(clear_min_page, min(margins))
            if min(margins) < CLEAR_MIN:
                issues.append('%s BOX_CLEARANCE c%d %s margins=%s' % (tag, c['id'], r, [round(m, 1) for m in margins]))
            if not (f[0] >= b[0] + 4 and f[1] >= b[1] + 4 and f[2] <= b[2] - 4 and f[3] <= b[3] - 4):
                issues.append('%s BOX_NOT_CONTAIN c%d %s' % (tag, c['id'], r))
        for r in members:
            if r in c['members']:
                continue
            if rect_overlap(fp[r], b, 0):
                issues.append('%s FOREIGN_IN_BOX c%d %s' % (tag, c['id'], r))
        # 标签锚点须在本簇框内且离框边 >= 20
        for s in stubs:
            if s['ref'] in c['members']:
                mx = (s['x1'] + s['x2']) / 2.0; my = (s['y1'] + s['y2']) / 2.0
                dm = min(mx - b[0], my - b[1], b[2] - mx, b[3] - my)
                if dm < 20:
                    issues.append('%s LABEL_NEAR_EDGE c%d %s.%s d=%.1f' % (tag, c['id'], s['ref'], s['pin'], dm))
    for a, b in itertools.combinations(cl, 2):
        if rect_overlap(a['box'], b['box'], 0):
            issues.append('%s BOX_OVERLAP c%d c%d' % (tag, a['id'], b['id']))
    gaps_info = []
    for a, b in itertools.combinations(cl, 2):
        ba, bb = a['box'], b['box']
        gx = max(bb[0] - ba[2], ba[0] - bb[2])
        gy = max(bb[1] - ba[3], ba[1] - bb[3])
        gaps_info.append((a['id'], b['id'], round(gx, 1), round(gy, 1)))
        if max(gx, gy) < GAP - 0.01:
            issues.append('%s BOX_TOO_CLOSE c%d c%d gx=%.1f gy=%.1f' % (tag, a['id'], b['id'], gx, gy))
    # 标题
    for c in cl:
        tx, ty = c['title_xy']
        approx_w = sum(14.0 if ord(ch) > 0x2E80 else 8.0 for ch in c['title'])
        tr = [tx, ty, tx + approx_w, ty + 16]
        if tr[2] > X1 or tr[3] > 790:
            issues.append('%s TITLE_OUT c%d %s' % (tag, c['id'], tr))
        if tx + approx_w > c['box'][2]:
            issues.append('%s TITLE_WIDER_THAN_BOX c%d' % (tag, c['id']))
        for r, b in body.items():
            if rect_overlap(tr, b, 0):
                issues.append('%s TITLE_ON_BODY c%d %s' % (tag, c['id'], r))
        for c2 in cl:
            if c2 is not c and rect_overlap(tr, c2['box'], 0):
                issues.append('%s TITLE_ON_BOX c%d c%d' % (tag, c['id'], c2['id']))
    pm_title = next(pg for pg in PLAN2['pages'] if pg['tag'] == tag)['page_title']
    header = [30, 795, 30 + sum(18.0 if ord(ch) > 0x2E80 else 9.0 for ch in pm_title), 795 + 20]
    for c in cl:
        if rect_overlap(header, [c['title_xy'][0], c['title_xy'][1], c['title_xy'][0] + 200, c['title_xy'][1] + 16], 0):
            issues.append('%s HEADER_ON_TITLE c%d' % (tag, c['id']))
        if rect_overlap(header, c['box'], 0):
            issues.append('%s HEADER_ON_BOX c%d' % (tag, c['id']))
    area_region = (X1 - X0) * (Y1 - Y0)
    report['pages'][tag] = {
        'coverage': round(cov / area_region, 4),
        'minClearance': round(clear_min_page, 1),
        'gaps': gaps_info,
    }
    print('%s coverage %.1f%%  minClear %.1f  gaps %s' % (tag, cov / area_region * 100, clear_min_page, gaps_info))

print('\nissues:', len(issues))
for i in issues[:80]:
    print(' ', i)
if issues:
    raise SystemExit('布局校验未通过，未写出 apply 脚本')

# ---------------- 输出 plan ----------------
plan = {
    'meta': {
        'version': 'v3', 'stub_length': 60, 'gap': GAP,
        'region': [X0, Y0, X1, Y1], 'titleblock_keepout': KEEP,
        'min_clearance': CLEAR_MIN, 'page_size': [1170, 825],
    },
    'pages': [],
}
for pm in PAGES_META:
    tag = pm['tag']
    res = page_results[tag]
    st = STATE[tag]
    plan['pages'].append({
        'tag': tag, 'uuid': st['uuid'], 'name': st['name'],
        'page_title': next(pg for pg in PLAN2['pages'] if pg['tag'] == tag)['page_title'],
        'clusters': [{
            'id': cid, 'name': by_id[cid]['name'], 'title': by_id[cid]['title'],
            'members': by_id[cid]['members'], 'box': [round(v, 1) for v in by_id[cid]['box']],
            'title_xy': [round(v, 1) for v in by_id[cid]['title_xy']],
        } for cid in res['clusters']],
        'components': [{'ref': r, 'x': res['comp_pos'][r][0], 'y': res['comp_pos'][r][1]} for r in sorted(res['comp_pos'])],
        'stubs': res['stubs'],
        'report': report['pages'][tag],
    })
json.dump(plan, open(ROOT + 'design/uno-multipage-plan-v3.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

# ---------------- 生成每页 apply JS ----------------
for pm in PAGES_META:
    tag = pm['tag']
    res = page_results[tag]
    st = STATE[tag]
    cl = [by_id[i] for i in res['clusters']]
    # 器件 id：按当前位号取（页面内 1 个图框无位号，不在 MOVES 内）
    comp_by_des = {c['des']: c for c in st['comps'] if c.get('des')}
    moves = []
    for cid in res['clusters']:
        for r in by_id[cid]['members']:
            c = comp_by_des[r]
            moves.append({'id': c['id'], 'ref': r, 'x': res['comp_pos'][r][0], 'y': res['comp_pos'][r][1]})
    # 文本：页内 1 条页眉（保持不动） + 各簇标题（挪到新框上边）
    keep_main = [t for t in st['texts'] if 'Arduino UNO R3' in t['content']]
    assert len(keep_main) == 1
    texts = []
    for cid in res['clusters']:
        pref = str(cid) + '  '
        cand = [t for t in st['texts'] if t['content'].startswith(pref)]
        assert len(cand) == 1, (tag, cid, [t['content'] for t in st['texts']])
        t = cand[0]
        cx, cy = by_id[cid]['title_xy']
        texts.append({'id': t['id'], 'content': t['content'], 'x': round(cx, 1), 'y': round(cy, 1)})
    del_rects = [r['id'] for r in st['rects']]
    new_rects = [{
        'x': round(b['box'][0], 1), 'y': round(b['box'][3], 1),
        'w': round(b['box'][2] - b['box'][0], 1), 'h': round(b['box'][3] - b['box'][1], 1),
    } for b in [by_id[i] for i in res['clusters']]]
    stubs = [[s['ref'], s['pin'], s['net'], s['x1'], s['y1'], s['x2'], s['y2']] for s in res['stubs']]

    js = """// 自动生成：UNO R3 多图页布局 v3 %(tag)s（%(name)s）——扩框占满图页 + 簇居中
// 步骤：删旧导线/旧框 → 平移器件到新簇位置 → 挪簇标题 → 建新框 → 重建桩线 → save
const PAGE_UUID = '%(uuid)s';
const MOVES = %(moves)s;
const TEXTS = %(texts)s;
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
  // 1) 删旧导线（标签随线删除）
  const ws = (await eda.sch_PrimitiveWire.getAll()) || [];
  const wids = ws.map((w) => w.primitiveId);
  out.wireIds = wids.length;
  if (wids.length) out.wireDel = await eda.sch_PrimitiveWire.delete(wids).catch((e) => 'ERR ' + String(e).slice(0, 80));
  await sleep(900);
  out.wiresAfterDel = ((await eda.sch_PrimitiveWire.getAll()) || []).length;
  // 2) 删旧框
  out.rectDel = await eda.sch_PrimitiveRectangle.delete(DEL_RECTS).catch((e) => 'ERR ' + String(e).slice(0, 80));
  await sleep(500);
  out.rectsAfterDel = ((await eda.sch_PrimitiveRectangle.getAll()) || []).length;
  // 3) 移动器件（整簇平移到新框中心）
  out.moved = 0; out.moveErr = [];
  for (let i = 0; i < MOVES.length; i++) {
    const m = MOVES[i];
    try {
      const r = await eda.sch_PrimitiveComponent.modify(m.id, { x: m.x, y: m.y });
      if (r) out.moved++; else out.moveErr.push([m.ref, String(r).slice(0, 60)]);
    } catch (e) { out.moveErr.push([m.ref, String(e).slice(0, 80)]); }
    if (i %% 4 === 3) await sleep(120);
  }
  await sleep(800);
  // 4) 挪簇标题（贴新框上边）
  out.textMod = 0; out.textErr = [];
  for (const t of TEXTS) {
    try {
      const r = await eda.sch_PrimitiveText.modify(t.id, { x: t.x, y: t.y, content: t.content });
      if (r) out.textMod++; else out.textErr.push([t.content, String(r).slice(0, 60)]);
    } catch (e) { out.textErr.push([t.content, String(e).slice(0, 80)]); }
    await sleep(150);
  }
  // 5) 建新框
  out.rects = 0; out.rectErr = [];
  for (const r of NEW_RECTS) {
    try {
      const ret = await eda.sch_PrimitiveRectangle.create(r.x, r.y, r.w, r.h, 6, 0, '#FFA500', 'none', 2, null, null);
      if (ret) out.rects++;
    } catch (e) { out.rectErr.push(String(e).slice(0, 100)); }
    await sleep(180);
  }
  // 6) 重建桩线
  out.created = 0; out.stubErr = [];
  for (let i = 0; i < STUBS.length; i++) {
    const [ref, pin, net, x1, y1, x2, y2] = STUBS[i];
    try {
      const w = await eda.sch_PrimitiveWire.create([[x1, y1, x2, y2]], net);
      if (w && w.primitiveId) out.created++;
      else out.stubErr.push([ref, pin, net, 'ret']);
    } catch (e) { out.stubErr.push([ref, pin, net, String(e).slice(0, 100)]); }
    if (i %% 15 === 14) await sleep(120);
  }
  await sleep(1500);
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
        'tag': tag, 'name': st['name'], 'uuid': st['uuid'],
        'moves': json.dumps(moves, ensure_ascii=False),
        'texts': json.dumps(texts, ensure_ascii=False),
        'del_rects': json.dumps(del_rects),
        'new_rects': json.dumps(new_rects, ensure_ascii=False),
        'stubs': json.dumps(stubs, ensure_ascii=False),
    }
    fn = ROOT + 'scripts/build/uno-mv3-apply-%s.js' % tag.lower()
    open(fn, 'w', encoding='utf-8', newline='\n').write(js)
    print('wrote', fn, 'moves', len(moves), 'texts', len(texts), 'rects', len(new_rects), 'stubs', len(stubs))
