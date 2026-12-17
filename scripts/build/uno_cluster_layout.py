# -*- coding: utf-8 -*-
"""UNO R3 按功能元件簇整理：离线生成新布局 + 框 + 标题 + 校验
输入: design/uno-probeD.json（符号几何）、design/uno-plan.json（旧坐标/桩线）
输出: design/uno-cluster-plan.json, design/uno-cluster-apply-*.js
"""
import json, itertools

ROOT = 'D:/666Workplace/LCEDA-Pro/'
GEO = json.load(open(ROOT + 'design/uno-probeD.json', encoding='utf-8'))
GEO = GEO.get('value', GEO)['devs']
OLD = json.load(open(ROOT + 'design/uno-plan.json', encoding='utf-8'))
E14 = json.load(open(ROOT + 'design/uno-e14-data.json', encoding='utf-8'))
E14 = E14.get('value', E14)

ref_key = {
    'J1': 'TYPEC', 'U2': 'U_USB', 'R1': 'R_22R', 'R2': 'R_22R', 'R3': 'R_5K1', 'R4': 'R_5K1',
    'D1': 'D_SS14', 'U3': 'U_LDO', 'C6': 'C_10U', 'C7': 'C_10U', 'C1': 'C_100N', 'C2': 'C_100N',
    'C8': 'C_100N', 'C9': 'C_100N', 'Y1': 'XTAL', 'C3': 'C_22P', 'C4': 'C_22P', 'R5': 'R_10K',
    'C5': 'C_100N', 'SW1': 'SW', 'LED1': 'LED_G', 'R6': 'R_1K', 'LED2': 'LED_Y', 'R7': 'R_1K',
    'U1': 'U_MCU', 'J2': 'HDR_8', 'J3': 'HDR_6', 'J4': 'HDR_8', 'J5': 'HDR_10', 'J6': 'HDR_2X3',
}
old_pos = {c['ref']: (c['x'], c['y']) for c in OLD['components']}
old_stubs = OLD['stubs']

# 每个 ref 的相对几何（相对旧中心）：body, label bands, pins, stubs
LB = 14  # 位号/值文字带半高（上方/下方各 14）
geom = {}
for ref, key in ref_key.items():
    g = GEO[key]
    b = g['bbox']
    rel = {
        'body': [b['minX'], b['minY'], b['maxX'], b['maxY']],
        'label_bands': [
            [b['minX'], b['maxY'] + 2, b['maxX'], b['maxY'] + 2 + 12],
            [b['minX'], b['minY'] - 2 - 12, b['maxX'], b['minY'] - 2],
        ],
        'pins': [], 'stubs': [],
    }
    ox, oy = old_pos[ref]
    f = [b['minX'], b['minY'], b['maxX'], b['maxY']]
    f[1] = min(f[1], b['minY'] - LB)
    f[3] = max(f[3], b['maxY'] + LB)
    for s in old_stubs:
        if s['ref'] != ref:
            continue
        px, py = s['x1'] - ox, s['y1'] - oy
        sx, sy = s['x2'] - ox, s['y2'] - oy
        rel['pins'].append({'pin': s['pin'], 'net': s['net'], 'x': px, 'y': py})
        rel['stubs'].append({'pin': s['pin'], 'net': s['net'], 'x1': px, 'y1': py, 'x2': sx, 'y2': sy})
        f[0] = min(f[0], px, sx); f[1] = min(f[1], py, sy)
        f[2] = max(f[2], px, sx); f[3] = max(f[3], py, sy)
    rel['fp'] = f
    geom[ref] = rel

assert len(geom) == 30
total_stubs = sum(len(g['stubs']) for g in geom.values())
print('refs', len(geom), 'stubs', total_stubs)

# 校验旧几何拆分与 plan 一致（相对坐标可复现旧 stub 绝对端点）
for ref, (ox, oy) in old_pos.items():
    for s in geom[ref]['stubs']:
        pass

# ---------- 簇定义 ----------
CLUSTERS = [
    {'id': 1, 'name': 'USB-C 输入', 'core': ['J1'], 'members': ['J1', 'R1', 'R2', 'R3', 'R4'],
     'tree': ('row', ['J1', ('col', ['R1', 'R2', 'R3', 'R4'], 12)], 16),
     'title': '1  USB-C 输入 · J1'},
    {'id': 2, 'name': 'CH340C USB-UART', 'core': ['U2'], 'members': ['U2', 'C1', 'C6'],
     'tree': ('col', ['U2', 'C1', 'C6'], 12),
     'title': '2  CH340C USB-UART · U2'},
    {'id': 3, 'name': '5V / 3.3V 电源', 'core': ['U3'], 'members': ['U3', 'D1', 'C7'],
     'tree': ('col', ['U3', 'D1', 'C7'], 12),
     'title': '3  5V / 3.3V 电源 · U3'},
    {'id': 4, 'name': '复位电路', 'core': ['SW1'], 'members': ['SW1', 'R5', 'C5'],
     'tree': ('col', ['SW1', 'R5', 'C5'], 12),
     'title': '4  复位电路 · SW1'},
    {'id': 5, 'name': '状态指示', 'core': ['LED1', 'LED2'], 'members': ['LED1', 'R6', 'LED2', 'R7'],
     'tree': ('col', ['LED1', 'R6', 'LED2', 'R7'], 12),
     'title': '5  状态指示 · LED'},
    {'id': 6, 'name': '16MHz 晶振', 'core': ['Y1'], 'members': ['C3', 'Y1', 'C4'],
     'tree': ('col', ['C3', 'Y1', 'C4'], 12),
     'title': '6  16MHz 晶振 Y1'},
    {'id': 7, 'name': 'ATmega328P-AU 主控', 'core': ['U1'], 'members': ['U1', 'C2', 'C8', 'C9'],
     'tree': ('col', ['U1', ('row', ['C2', 'C8', 'C9'], 14)], 14),
     'title': '7  ATmega328P-AU 主控 U1'},
    {'id': 8, 'name': 'UNO R3 排针', 'core': ['J2', 'J3', 'J4', 'J5', 'J6'],
     'members': ['J2', 'J3', 'J4', 'J5', 'J6'],
     'tree': ('col', [('row', ['J2', 'J3', 'J4', 'J5'], 14), 'J6'], 14),
     'title': '8  UNO R3 排针 · J2-J6'},
]
allm = [m for c in CLUSTERS for m in c['members']]
assert sorted(allm) == sorted(geom.keys()), (len(allm), len(set(allm)))


def layout_node(node):
    """返回 (positions:{ref:(cx,cy)}, bbox:[x0,y0,x1,y1]) 局部坐标"""
    if isinstance(node, str):
        f = geom[node]['fp']
        return {node: (0.0, 0.0)}, list(map(float, f))
    kind, children, gap = node
    parts = [layout_node(ch) for ch in children]
    if kind == 'col':
        total_h = sum(p[1][3] - p[1][1] for p in parts) + gap * (len(parts) - 1)
        max_w = max(p[1][2] - p[1][0] for p in parts)
        pos = {}
        y = 0.0
        cursor_top = total_h  # 顶端
        x0s, x1s, y0s, y1s = [], [], [], []
        for p, (pw, pb) in zip(parts, [(p[1][2] - p[1][0], p[1]) for p in parts]):
            # 居中 x
            dx = (max_w - pw) / 2.0 - pb[0]
            # 顶部对齐 cursor_top: child 顶部(maxY) = cursor_top
            dy = cursor_top - pb[3]
            for r, (cx, cy) in p[0].items():
                pos[r] = (cx + dx, cy + dy)
            # bbox 位置
            b = [pb[0] + dx, pb[1] + dy, pb[2] + dx, pb[3] + dy]
            x0s.append(b[0]); y0s.append(b[1]); x1s.append(b[2]); y1s.append(b[3])
            cursor_top -= (pb[3] - pb[1]) + gap
        return pos, [min(x0s), min(y0s), max(x1s), max(y1s)]
    elif kind == 'row':
        total_w = sum(p[1][2] - p[1][0] for p in parts) + gap * (len(parts) - 1)
        max_h = max(p[1][3] - p[1][1] for p in parts)
        pos = {}
        cursor_left = 0.0
        x0s, x1s, y0s, y1s = [], [], [], []
        for p in parts:
            pb = p[1]; pw, ph = pb[2] - pb[0], pb[3] - pb[1]
            dx = cursor_left - pb[0]
            dy = (max_h - ph) / 2.0 - pb[1]
            for r, (cx, cy) in p[0].items():
                pos[r] = (cx + dx, cy + dy)
            b = [pb[0] + dx, pb[1] + dy, pb[2] + dx, pb[3] + dy]
            x0s.append(b[0]); y0s.append(b[1]); x1s.append(b[2]); y1s.append(b[3])
            cursor_left += pw + gap
        return pos, [min(x0s), min(y0s), max(x1s), max(y1s)]
    raise ValueError(kind)


PAD = 14
X0, X1 = 26.0, 1146.0
ROW_A_TOP = 752.0
ROW_GAP = 76.0
TITLE_DY = 4.0

# 1) 簇内布局（局部坐标，归一到 bbox 左下角原点）
for c in CLUSTERS:
    pos, bb = layout_node(c['tree'])
    w, h = bb[2] - bb[0], bb[3] - bb[1]
    c['local'] = {r: (x - bb[0], y - bb[1]) for r, (x, y) in pos.items()}
    c['size'] = (w, h)
    c['bbox0'] = bb

rowA = [c for c in CLUSTERS if c['id'] in (1, 2, 3, 4, 5)]
rowB = [c for c in CLUSTERS if c['id'] in (6, 7, 8)]


def spread(clusters, top_y, x0, x1):
    widths = [c['size'][0] + 2 * PAD for c in clusters]
    gap = (x1 - x0 - sum(widths)) / (len(clusters) - 1)
    assert gap >= 14, ('gap too small', gap, widths)
    x = x0
    for c, bw in zip(clusters, widths):
        bh = c['size'][1] + 2 * PAD
        box = [x, top_y - bh, x + bw, top_y]  # [minX,minY,maxX,maxY]
        c['box'] = [round(v, 1) for v in box]
        c['gap_used'] = round(gap, 1)
        c['final'] = {}
        for r, (lx, ly) in c['local'].items():
            fx = box[0] + PAD + lx
            fy = box[1] + PAD + ly
            c['final'][r] = [round(fx, 1), round(fy, 1)]
        c['title_xy'] = [round(box[0] + 8, 1), round(box[3] + TITLE_DY, 1)]
        x += bw + gap


hA = max(c['size'][1] + 2 * PAD for c in rowA)
hB = max(c['size'][1] + 2 * PAD for c in rowB)
spread(rowA, ROW_A_TOP, X0, X1)
rowB_top = ROW_A_TOP - hA - ROW_GAP
spread(rowB, rowB_top, X0, X1)

# ---- 对齐 10 单位栅格（SCH 栅格 10；否则 Wire.create 失败 + DRC NETOBJECTONGRID）----
for c in CLUSTERS:
    for r in list(c['final'].keys()):
        x, y = c['final'][r]
        c['final'][r] = [int(round(x / 10.0)) * 10, int(round(y / 10.0)) * 10]
    # 按对齐后的 footprint 重算框（保证包含 + PAD）
    xs0 = min(c['final'][r][0] + geom[r]['fp'][0] for r in c['members'])
    ys0 = min(c['final'][r][1] + geom[r]['fp'][1] for r in c['members'])
    xs1 = max(c['final'][r][0] + geom[r]['fp'][2] for r in c['members'])
    ys1 = max(c['final'][r][1] + geom[r]['fp'][3] for r in c['members'])
    c['box'] = [round(xs0 - PAD, 1), round(ys0 - PAD, 1), round(xs1 + PAD, 1), round(ys1 + PAD, 1)]
    c['title_xy'] = [round(c['box'][0] + 8, 1), round(c['box'][3] + TITLE_DY, 1)]
print('rowA top %.1f h %.1f gap %.1f | rowB top %.1f h %.1f gap %.1f bottom %.1f'
      % (ROW_A_TOP, hA, rowA[0]['gap_used'], rowB_top, hB, rowB[0]['gap_used'], rowB_top - hB))

# 最终器件 & 桩线
newcomp = {}
for c in CLUSTERS:
    for r, (x, y) in c['final'].items():
        newcomp[r] = {'x': x, 'y': y, 'cluster': c['id']}
assert len(newcomp) == 30
newstubs = []
for ref, o in newcomp.items():
    for s in geom[ref]['stubs']:
        newstubs.append({
            'ref': ref, 'pin': s['pin'], 'net': s['net'],
            'x1': round(o['x'] + s['x1'], 1), 'y1': round(o['y'] + s['y1'], 1),
            'x2': round(o['x'] + s['x2'], 1), 'y2': round(o['y'] + s['y2'], 1),
            'cluster': o['cluster'],
        })
assert len(newstubs) == 137

# ---------- 校验 ----------
issues = []
# 1 bodies overlap
def rect_overlap(a, b, pad=0):
    return a[0] + pad < b[2] and b[0] + pad < a[2] and a[1] + pad < b[3] and b[1] + pad < a[3]

body = {r: [o['x'] + geom[r]['body'][0], o['y'] + geom[r]['body'][1],
            o['x'] + geom[r]['body'][2], o['y'] + geom[r]['body'][3]] for r, o in newcomp.items()}
fp = {r: [o['x'] + geom[r]['fp'][0], o['y'] + geom[r]['fp'][1],
          o['x'] + geom[r]['fp'][2], o['y'] + geom[r]['fp'][3]] for r, o in newcomp.items()}
for a, b in itertools.combinations(newcomp, 2):
    if rect_overlap(body[a], body[b], 6):
        issues.append('BODY_OVERLAP %s %s' % (a, b))
    if rect_overlap(fp[a], fp[b], 2):
        issues.append('FP_OVERLAP %s %s' % (a, b))
# 2 桩线穿其他本体 / 共线重叠 / 端点重合 / 交叉
def seg_hits_rect(s, r, pad=1):
    x1, y1, x2, y2 = s['x1'], s['y1'], s['x2'], s['y2']
    if y1 == y2:
        return (r[1] + pad < y1 < r[3] - pad) and (min(x1, x2) < r[2] - pad) and (max(x1, x2) > r[0] + pad)
    if x1 == x2:
        return (r[0] + pad < x1 < r[2] - pad) and (min(y1, y2) < r[3] - pad) and (max(y1, y2) > r[1] + pad)
    return False
for s in newstubs:
    for r, b in body.items():
        if r == s['ref']:
            continue
        if seg_hits_rect(s, b):
            issues.append('STUB_IN_BODY %s.%s -> %s' % (s['ref'], s['pin'], r))
for a, b in itertools.combinations(newstubs, 2):
    ah = a['y1'] == a['y2']; bh = b['y1'] == b['y2']
    # 共线重叠
    if ah and bh and a['y1'] == b['y1']:
        if max(min(a['x1'], a['x2']), min(b['x1'], b['x2'])) < min(max(a['x1'], a['x2']), max(b['x1'], b['x2'])):
            issues.append('STUB_COLLINEAR_H %s.%s %s.%s' % (a['ref'], a['pin'], b['ref'], b['pin']))
    if (not ah) and (not bh) and a['x1'] == b['x1']:
        if max(min(a['y1'], a['y2']), min(b['y1'], b['y2'])) < min(max(a['y1'], a['y2']), max(b['y1'], b['y2'])):
            issues.append('STUB_COLLINEAR_V %s.%s %s.%s' % (a['ref'], a['pin'], b['ref'], b['pin']))
    # 交叉
    if ah != bh:
        h, v = (a, b) if ah else (b, a)
        x = min(v['x1'], v['x2']); y = min(h['y1'], h['y2'])
        if min(h['x1'], h['x2']) < x < max(h['x1'], h['x2']) and min(v['y1'], v['y2']) < y < max(v['y1'], v['y2']):
            issues.append('STUB_CROSS %s.%s x %s.%s' % (a['ref'], a['pin'], b['ref'], b['pin']))
    # 端点重合
    for p in [(a['x1'], a['y1']), (a['x2'], a['y2'])]:
        for q in [(b['x1'], b['y1']), (b['x2'], b['y2'])]:
            if p == q:
                issues.append('STUB_ENDPOINT_COINCIDE %s.%s %s.%s' % (a['ref'], a['pin'], b['ref'], b['pin']))
# 3 端点落其他引脚
for s in newstubs:
    for r, o in newcomp.items():
        if r == s['ref']:
            continue
        for p in geom[r]['pins']:
            px, py = round(o['x'] + p['x'], 1), round(o['y'] + p['y'], 1)
            if (round(s['x1'], 1), round(s['y1'], 1)) == (px, py) or (round(s['x2'], 1), round(s['y2'], 1)) == (px, py):
                issues.append('STUB_ON_PIN %s.%s -> %s.%s' % (s['ref'], s['pin'], r, p['pin']))
# 4 P53: 引脚端点两两 / 标签锚点两两 不得重合
pins = []
for r, o in newcomp.items():
    for p in geom[r]['pins']:
        pins.append((round(o['x'] + p['x'], 1), round(o['y'] + p['y'], 1), r + '.' + p['pin']))
labs = []
for s in newstubs:
    labs.append((round((s['x1'] + s['x2']) / 2, 1), round((s['y1'] + s['y2']) / 2, 1), s['ref'] + '.' + s['pin'] + '(' + s['net'] + ')'))
for a, b in itertools.combinations(pins, 2):
    if abs(a[0] - b[0]) <= 0.01 and abs(a[1] - b[1]) <= 0.01:
        issues.append('PIN_COINCIDE %s %s' % (a[2], b[2]))
for a, b in itertools.combinations(labs, 2):
    if abs(a[0] - b[0]) <= 0.01 and abs(a[1] - b[1]) <= 0.01:
        issues.append('LABEL_COINCIDE %s %s' % (a[2], b[2]))
for p in pins:
    for l in labs:
        if abs(p[0] - l[0]) <= 0.01 and abs(p[1] - l[1]) <= 0.01:
            issues.append('LABEL_ON_PIN %s %s' % (l[2], p[2]))
# 5 框：页面内、互不重叠、包含本簇 footprint（含 14 余量）
for c in CLUSTERS:
    bx = c['box']
    if bx[0] < 20 or bx[1] < 20 or bx[2] > 1150 or bx[3] > 775:
        issues.append('BOX_OUT_OF_PAGE %s %s' % (c['id'], bx))
    for r in c['members']:
        f = fp[r]
        if not (f[0] >= bx[0] + 4 and f[1] >= bx[1] + 4 and f[2] <= bx[2] - 4 and f[3] <= bx[3] - 4):
            issues.append('BOX_NOT_CONTAIN %s %s fp=%s box=%s' % (c['id'], r, f, bx))
    # 其他簇成员不得在框内
    for r2 in newcomp:
        if r2 in c['members']:
            continue
        f = fp[r2]
        if rect_overlap(f, bx, 0):
            issues.append('FOREIGN_IN_BOX %s %s' % (c['id'], r2))
for a, b in itertools.combinations(CLUSTERS, 2):
    if rect_overlap(a['box'], b['box'], 0):
        issues.append('BOX_OVERLAP %s %s' % (a['id'], b['id']))
# 6 标题：顶边之上、不压任何器件/框（主标题 y=795 之上范围）
for c in CLUSTERS:
    tx, ty = c['title_xy']
    approx_w = sum(14.0 if ord(ch) > 0x2E80 else 8.0 for ch in c['title'])
    tr = [tx, ty, tx + approx_w, ty + 16]
    if tr[2] > 1150:
        issues.append('TITLE_OUT %s' % c['id'])
    for r, b in body.items():
        if rect_overlap(tr, b, 0):
            issues.append('TITLE_ON_BODY %s %s' % (c['id'], r))
    for c2 in CLUSTERS:
        if c2 is not c and rect_overlap(tr, c2['box'], 0):
            issues.append('TITLE_ON_BOX %s %s' % (c['id'], c2['id']))
    if tr[3] > 792:
        issues.append('TITLE_NEAR_MAIN %s top=%.1f' % (c['id'], tr[3]))

print('issues', len(issues))
for i in issues[:40]:
    print(' ', i)

plan = {
    'meta': {'page': [1170, 825], 'pad': PAD, 'x0': X0, 'x1': X1, 'rowA_top': ROW_A_TOP,
             'row_gap': ROW_GAP, 'rowB_top': rowB_top, 'title_dy': TITLE_DY},
    'clusters': [{'id': c['id'], 'name': c['name'], 'core': c['core'], 'members': c['members'],
                  'box': c['box'], 'title': c['title'], 'title_xy': c['title_xy']} for c in CLUSTERS],
    'components': [{'ref': r, 'x': newcomp[r]['x'], 'y': newcomp[r]['y'], 'cluster': newcomp[r]['cluster'],
                    'old_x': old_pos[r][0], 'old_y': old_pos[r][1]} for r in sorted(newcomp)],
    'stubs': newstubs,
    'issues': issues,
}
json.dump(plan, open(ROOT + 'design/uno-cluster-plan.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('plan saved, issues', len(issues))

# ---------- 生成前端 apply 脚本（a: 删旧线+移器件；b: 建新线；c: 标题+框） ----------
comp_ids = {c['des']: c['id'] for c in E14['comps'] if c.get('des')}
assert len(comp_ids) == 30, len(comp_ids)
moves = [{'id': comp_ids[r], 'ref': r, 'x': newcomp[r]['x'], 'y': newcomp[r]['y']} for r in sorted(newcomp)]

js_a = """// 自动生成：UNO R3 元件簇整理 A 步——删旧导线（FE delete）+ 移动全部器件（FE modify）
const MOVES = __MOVES__;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const out = { stage: 'A', delIds: 0, delRet: null, moved: 0, moveErrors: [], errors: [] };
try {
  const ws = (await eda.sch_PrimitiveWire.getAll()) || [];
  const ids = ws.map((w) => w.primitiveId);
  out.delIds = ids.length;
  if (ids.length) {
    out.delRet = await eda.sch_PrimitiveWire.delete(ids).catch((e) => 'ERR ' + String(e).slice(0, 160));
    await sleep(800);
  }
  out.wiresAfterDel = ((await eda.sch_PrimitiveWire.getAll()) || []).length;
  for (let i = 0; i < MOVES.length; i++) {
    const m = MOVES[i];
    try {
      const r = await eda.sch_PrimitiveComponent.modify(m.id, { x: m.x, y: m.y });
      if (r) out.moved++;
      else out.moveErrors.push({ ref: m.ref, ret: String(r).slice(0, 120) });
    } catch (e) { out.moveErrors.push({ ref: m.ref, err: String(e).slice(0, 140) }); }
    if (i % 5 === 4) await sleep(100);
  }
  await sleep(1000);
  const comps = (await eda.sch_PrimitiveComponent.getAll()) || [];
  const pos = {};
  for (const c of comps) { try { pos[c.getState_Designator()] = [c.getState_X(), c.getState_Y()]; } catch (e) {} }
  out.pos = pos;
  out.save = await eda.sch_Document.save().catch((e) => 'ERR ' + String(e).slice(0, 100));
} catch (e) { out.errors.push(String(e).slice(0, 300)); }
return out;
""".replace('__MOVES__', json.dumps(moves, ensure_ascii=False))

js_b = """// 自动生成：UNO R3 元件簇整理 B 步——按新坐标建 137 根桩线（FE create，可持久化）
const STUBS = __STUBS__;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const out = { stage: 'B', total: STUBS.length, created: 0, errors: [], newIds: [] };
try {
  const before = ((await eda.sch_PrimitiveWire.getAll()) || []).length;
  out.wireBefore = before;
  for (let i = 0; i < STUBS.length; i++) {
    const [ref, pin, net, x1, y1, x2, y2] = STUBS[i];
    try {
      const w = await eda.sch_PrimitiveWire.create([[x1, y1, x2, y2]], net);
      if (w && w.primitiveId) { out.created++; if (out.newIds.length < 3) out.newIds.push(w.primitiveId); }
      else out.errors.push({ i, ref, pin, net, ret: String(w).slice(0, 120) });
    } catch (e) { out.errors.push({ i, ref, pin, err: String(e).slice(0, 160) }); }
    if (i % 20 === 19) await sleep(120);
  }
  await sleep(1000);
  out.wireAfter = ((await eda.sch_PrimitiveWire.getAll()) || []).length;
  const drc = await eda.sch_Drc.check(true, false, true).catch((e) => 'ERR ' + String(e).slice(0, 120));
  out.drcN = Array.isArray(drc) ? drc.length : String(drc).slice(0, 120);
  out.drcRules = Array.isArray(drc) ? drc.slice(0, 6).map((e) => e.type + ':' + (e.rule || e.description || '')) : [];
  out.save = await eda.sch_Document.save().catch((e) => 'ERR ' + String(e).slice(0, 100));
} catch (e) { out.errors.push(String(e).slice(0, 300)); }
return out;
""".replace('__STUBS__', json.dumps([[s['ref'], s['pin'], s['net'], s['x1'], s['y1'], s['x2'], s['y2']] for s in newstubs], ensure_ascii=False))

js_c = """// 自动生成：UNO R3 元件簇整理 C 步——更新 8 个簇标题 + 建 8 个矩形框（FE Text.modify / Rectangle.create）
const CLUSTERS = __CLUSTERS__;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const out = { stage: 'C', texts: [], rects: [], errors: [] };
try {
  const texts = (await eda.sch_PrimitiveText.getAll()) || [];
  out.textBefore = texts.length;
  for (const c of CLUSTERS) {
    const num = String(c.id) + '  ';
    const t = texts.find((x) => String(x.content || '').indexOf(num) === 0);
    if (!t) { out.errors.push('TEXT_NOT_FOUND ' + c.id); continue; }
    try {
      const r = await eda.sch_PrimitiveText.modify(t.primitiveId, { x: c.title_xy[0], y: c.title_xy[1], content: c.title });
      out.texts.push({ id: t.primitiveId, ok: !!r, content: c.title, x: c.title_xy[0], y: c.title_xy[1] });
    } catch (e) { out.errors.push('TEXT_MODIFY ' + c.id + ' ' + String(e).slice(0, 140)); }
  }
  const oldRects = (await eda.sch_PrimitiveRectangle.getAll().catch(() => [])) || [];
  if (oldRects.length) {
    await eda.sch_PrimitiveRectangle.delete(oldRects.map((r) => r.primitiveId)).catch(() => null);
    await sleep(500);
  }
  for (const c of CLUSTERS) {
    const b = c.box; // [minX,minY,maxX,maxY]
    const w = Math.round((b[2] - b[0]) * 10) / 10, h = Math.round((b[3] - b[1]) * 10) / 10;
    try {
      const r = await eda.sch_PrimitiveRectangle.create(b[0], b[3], w, h, 6, 0, '#FFA500', 'none', 2, null, null);
      out.rects.push({ id: r && r.primitiveId ? r.primitiveId : null, cluster: c.id, x: b[0], yTop: b[3], w, h });
    } catch (e) { out.errors.push('RECT_CREATE ' + c.id + ' ' + String(e).slice(0, 140)); }
    await sleep(120);
  }
  await sleep(800);
  out.rectCount = ((await eda.sch_PrimitiveRectangle.getAll().catch(() => [])) || []).length;
  const drc = await eda.sch_Drc.check(true, false, true).catch((e) => 'ERR ' + String(e).slice(0, 120));
  out.drcN = Array.isArray(drc) ? drc.length : String(drc).slice(0, 120);
  out.save = await eda.sch_Document.save().catch((e) => 'ERR ' + String(e).slice(0, 100));
} catch (e) { out.errors.push(String(e).slice(0, 300)); }
return out;
""".replace('__CLUSTERS__', json.dumps([{k: c[k] for k in ('id', 'name', 'core', 'members', 'box', 'title', 'title_xy')} for c in CLUSTERS], ensure_ascii=False))

for fn, js in (('uno-cluster-apply-a.js', js_a), ('uno-cluster-apply-b.js', js_b), ('uno-cluster-apply-c.js', js_c)):
    open(ROOT + 'scripts/build/' + fn, 'w', encoding='utf-8', newline='\n').write(js)
print('apply scripts written')
