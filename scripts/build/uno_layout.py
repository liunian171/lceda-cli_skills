#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""UNO R3 最小系统板：离线布局 + 桩线碰撞预检
输入 design/uno-probeD.json（符号几何普查）
输出 design/uno-plan.json（器件坐标 + 每根桩线的绝对端点与网络名）+ 诊断
规则：所有引脚一律引出 L 长桩线，靠网络名全局连接（已实测同名跨组合并）
"""
import json, sys, itertools

GEO = json.load(open(r'D:/666Workplace/LCEDA-Pro/design/uno-probeD.json', encoding='utf-8'))
# 剥离 CLI 信封
def unwrap(o):
    return o['value'] if isinstance(o, dict) and 'value' in o else o
DEV = unwrap(GEO)['devs']

L = 30          # 桩线长度
MARGIN = 8      # 器件本体最小间距

# ---- 器件实例：(ref, geo_key, x, y, stub_len) ----
# 纵向间距经验值：符号本体 h 最大 31，位号（上）+ 值（下）各占约 12 → 同列相邻 ≥ 46 才不压
C = [
    # 左：USB-C / CH340C / 串阻 / 电源
    ('J1',  'TYPEC',   110, 640, 40),
    ('U2',  'U_USB',   300, 640, 40),
    ('R1',  'R_22R',   300, 520, 40),
    ('R2',  'R_22R',   300, 470, 40),
    ('R3',  'R_5K1',   300, 420, 40),
    ('R4',  'R_5K1',   300, 370, 40),
    ('D1',  'D_SS14',  160, 470, 40),
    ('U3',  'U_LDO',   180, 300, 40),
    ('C6',  'C_10U',   180, 240, 40),
    ('C7',  'C_10U',   180, 190, 40),
    # 中：去耦 / 晶振 / 复位 / 指示
    ('C1',  'C_100N',  450, 770, 40),
    ('C2',  'C_100N',  450, 720, 40),
    ('C8',  'C_100N',  450, 670, 40),
    ('C9',  'C_100N',  450, 620, 40),
    ('Y1',  'XTAL',    450, 565, 40),
    ('C3',  'C_22P',   450, 515, 40),
    ('C4',  'C_22P',   450, 465, 40),
    ('R5',  'R_10K',   450, 415, 40),
    ('C5',  'C_100N',  450, 365, 40),
    ('SW1', 'SW',      450, 300, 40),
    ('LED1','LED_G',   450, 220, 40),
    ('R6',  'R_1K',    450, 170, 40),
    ('LED2','LED_Y',   450, 120, 40),
    ('R7',  'R_1K',    450, 70, 40),
    # 中：MCU
    ('U1',  'U_MCU',   760, 470, 40),
    # 右：排针
    ('J2',  'HDR_8',   1050, 700, 40),
    ('J3',  'HDR_6',   1050, 540, 40),
    ('J4',  'HDR_8',   1050, 400, 40),
    ('J5',  'HDR_10',  1050, 250, 40),
    ('J6',  'HDR_2X3', 920, 760, 40),
]

# ---- 网络连接表：net -> [(ref, pinNumber)] ----
NETS = {
    'GND': [('U1','3'),('U1','5'),('U1','21'),('U2','1'),('U3','1'),('J1','A1B12'),('J1','B1A12'),
            ('J1','1'),('J1','2'),('J1','3'),('J1','4'),('R3','2'),('R4','2'),('C1','2'),('C2','2'),
            ('C3','2'),('C4','2'),('C6','2'),('C7','2'),('C8','2'),('C9','2'),('LED1','1'),('LED2','2'),
            ('SW1','4'),('SW1','3'),('J2','6'),('J2','7'),('J5','7'),('J6','6')],
    '+5V': [('U1','4'),('U1','6'),('U1','18'),('U2','16'),('U3','3'),('J1','A4B9'),('J1','B4A9'),
            ('R5','2'),('R6','1'),('C6','1'),('C8','1'),('C9','1'),('D1','2'),('J2','2'),('J2','5'),
            ('J6','2')],
    '+3V3': [('U3','2'),('U3','4'),('C7','1'),('J2','4')],
    'VIN': [('D1','1'),('J2','8')],
    'RESET': [('U1','29'),('R5','1'),('C5','2'),('SW1','1'),('SW1','2'),('J2','3'),('J6','5')],
    'DTR': [('U2','13'),('C5','1')],
    'CH_V3': [('U2','4'),('C1','1')],
    'AREF': [('U1','20'),('C2','1'),('J5','8')],
    'XTAL1': [('U1','7'),('Y1','1'),('C3','1')],
    'XTAL2': [('U1','8'),('Y1','2'),('C4','1')],
    'USB_DP': [('J1','A6'),('J1','B6'),('R1','1')],
    'USB_DN': [('J1','A7'),('J1','B7'),('R2','1')],
    'UD_P': [('R1','2'),('U2','5')],
    'UD_N': [('R2','2'),('U2','6')],
    'CC1': [('J1','A5'),('R3','1')],
    'CC2': [('J1','B5'),('R4','1')],
    'PWR_LED': [('R6','2'),('LED1','2')],
    'D13_LED': [('R7','2'),('LED2','1')],
    'D0': [('U1','30'),('U2','2'),('J4','1')],
    'D1': [('U1','31'),('U2','3'),('J4','2')],
    'D2': [('U1','32'),('J4','3')],
    'D3': [('U1','1'),('J4','4')],
    'D4': [('U1','2'),('J4','5')],
    'D5': [('U1','9'),('J4','6')],
    'D6': [('U1','10'),('J4','7')],
    'D7': [('U1','11'),('J4','8')],
    'D8': [('U1','12'),('J5','1')],
    'D9': [('U1','13'),('J5','2')],
    'D10': [('U1','14'),('J5','3')],
    'D11': [('U1','15'),('J5','4'),('J6','4')],
    'D12': [('U1','16'),('J5','5'),('J6','1')],
    'D13': [('U1','17'),('J5','6'),('J6','3'),('R7','1')],
    'A0': [('U1','23'),('J3','1')],
    'A1': [('U1','24'),('J3','2')],
    'A2': [('U1','25'),('J3','3')],
    'A3': [('U1','26'),('J3','4')],
    'A4': [('U1','27'),('J3','5'),('J5','9')],
    'A5': [('U1','28'),('J3','6'),('J5','10')],
}

# y 轴向上：top 引脚在 +y 侧，向外即 +y
DIR = {'left': (-1, 0), 'right': (1, 0), 'top': (0, 1), 'bottom': (0, -1)}

inst = {}
for ref, key, x, y, sl in C:
    d = DEV[key]
    pins = {}
    for p in d['pins']:
        pins[str(p['n'])] = dict(num=str(p['n']), name=p['name'], x=x + p['x'], y=y + p['y'],
                                 px=p['x'], py=p['y'], side=p['side'])
    bb = d['bbox']
    inst[ref] = dict(ref=ref, key=key, name=d['name'], lcsc=d['lcsc'], x=x, y=y, sl=sl,
                     pins=pins, bbox=dict(minX=x + bb['minX'], minY=y + bb['minY'],
                                          maxX=x + bb['maxX'], maxY=y + bb['maxY']),
                     bodyRel=[bb['minX'], bb['minY'], bb['maxX'], bb['maxY']])

# 每根桩线
stubs, orphan = [], []
pin2net = {}
for net, plist in NETS.items():
    for ref, pn in plist:
        if ref not in inst:
            orphan.append((ref, pn, net)); continue
        if pn not in inst[ref]['pins']:
            orphan.append((ref, pn, net)); continue
        if (ref, pn) in [(s['ref'], s['pin']) for s in stubs]:
            orphan.append((ref, pn, net)); continue
        p = inst[ref]['pins'][pn]
        dx, dy = DIR[p['side']]
        cx, cy = p['x'] + dx * inst[ref]['sl'], p['y'] + dy * inst[ref]['sl']
        stubs.append(dict(ref=ref, pin=pn, net=net, seg=[p['x'], p['y'], cx, cy],
                          side=p['side'], x1=p['x'], y1=p['y'], x2=cx, y2=cy))
        pin2net[(ref, pn)] = net

# 未连接的引脚（报告用）
unused = []
for ref, o in inst.items():
    for pn in o['pins']:
        if (ref, pn) not in pin2net:
            unused.append((ref, pn, o['pins'][pn]['name']))

# ---------- 检查 ----------
issues = []
# 1 器件本体重叠
refs = list(inst)
for a, b in itertools.combinations(refs, 2):
    A, B = inst[a]['bbox'], inst[b]['bbox']
    if A['minX'] - MARGIN < B['maxX'] and B['minX'] - MARGIN < A['maxX'] and A['minY'] - MARGIN < B['maxY'] and B['minY'] - MARGIN < A['maxY']:
        issues.append(f'BODY_OVERLAP {a}{A} {b}{B}')
# 2 桩线穿本体
def seg_in_rect(s, r, pad=1):
    x1, y1, x2, y2 = s
    if y1 == y2:
        return (r['minY'] + pad < y1 < r['maxY'] - pad) and (min(x1, x2) < r['maxX'] - pad) and (max(x1, x2) > r['minX'] + pad)
    if x1 == x2:
        return (r['minX'] + pad < x1 < r['maxX'] - pad) and (min(y1, y2) < r['maxY'] - pad) and (max(y1, y2) > r['minY'] + pad)
    return False
for s in stubs:
    for ref, o in inst.items():
        if seg_in_rect([s['x1'], s['y1'], s['x2'], s['y2']], o['bbox']):
            issues.append(f"STUB_IN_BODY {s['ref']}.{s['pin']}({s['net']}) in {ref}")
# 3 桩线互相共线重叠 / 端点重合
def collinear_overlap(s, t):
    # 同为水平或同为垂直
    if s['y1'] == s['y2'] == t['y1'] == t['y2']:
        lo = max(min(s['x1'], s['x2']), min(t['x1'], t['x2']))
        hi = min(max(s['x1'], s['x2']), max(t['x1'], t['x2']))
        return lo < hi
    if s['x1'] == s['x2'] == t['x1'] == t['x2']:
        lo = max(min(s['y1'], s['y2']), min(t['y1'], t['y2']))
        hi = min(max(s['y1'], s['y2']), max(t['y1'], t['y2']))
        return lo < hi
    return False
for a, b in itertools.combinations(stubs, 2):
    if a['net'] == b['net'] and collinear_overlap(a, b):
        issues.append(f"SAME_NET_OVERLAP {a['ref']}.{a['pin']} ~ {b['ref']}.{b['pin']} ({a['net']})")
    elif collinear_overlap(a, b):
        issues.append(f"DIFF_NET_OVERLAP_SHORT {a['ref']}.{a['pin']}({a['net']}) ~ {b['ref']}.{b['pin']}({b['net']})")
    # 端点压在别的桩线端点（不同网络=短接）
    for p in [(a['x1'], a['y1']), (a['x2'], a['y2'])]:
        for q in [(b['x1'], b['y1']), (b['x2'], b['y2'])]:
            if p == q and a['net'] != b['net']:
                issues.append(f"ENDPOINT_TOUCH {a['ref']}.{a['pin']}({a['net']}) {p} ~ {b['ref']}.{b['pin']}({b['net']})")
# 3b 桩线十字交叉（电气不连通，但影响可读；仅告警）
def cross(a, b):
    ah = a['y1'] == a['y2']; bh = b['y1'] == b['y2']
    if ah == bh: return False
    h, v = (a, b) if ah else (b, a)
    x = min(v['x1'], v['x2']); y = min(h['y1'], h['y2'])
    return (min(h['x1'], h['x2']) < x < max(h['x1'], h['x2'])) and (min(v['y1'], v['y2']) < y < max(v['y1'], v['y2']))
for a, b in itertools.combinations(stubs, 2):
    if cross(a, b):
        issues.append(f"CROSS(vision) {a['ref']}.{a['pin']}({a['net']}) x {b['ref']}.{b['pin']}({b['net']})")
# 4 桩线端点落在别的引脚上
for s in stubs:
    for ref, o in inst.items():
        for pn, p in o['pins'].items():
            if (ref, pn) == (s['ref'], s['pin']):
                continue
            for (px, py) in [(s['x1'], s['y1']), (s['x2'], s['y2'])]:
                if px == p['x'] and py == p['y']:
                    issues.append(f"STUB_END_ON_PIN {s['ref']}.{s['pin']} -> {ref}.{pn}({p['name']})")

# ---------- 5 注释文字带（位号在上、值在下）碰撞 ----------
# 位号/值文字位置由库符号定义决定，CLI 无法单实例偏移 → 只能在布局上留白
LB_H = 12          # 一行文字带高度（含行距）
LB_LIFT = 2        # 文字带与本体之间的间隙
for ref, o in inst.items():
    bb = o['bbox']
    w = max(40, (bb['maxX'] - bb['minX']) + 20)
    cx = (bb['minX'] + bb['maxX']) / 2.0
    o['labelUp'] = dict(minX=cx - w / 2, maxX=cx + w / 2,
                        minY=bb['maxY'] + LB_LIFT, maxY=bb['maxY'] + LB_LIFT + LB_H)
    o['labelDn'] = dict(minX=cx - w / 2, maxX=cx + w / 2,
                        minY=bb['minY'] - LB_LIFT - LB_H, maxY=bb['minY'] - LB_LIFT)

def rect_overlap(a, b, pad=0):
    return (a['minX'] + pad < b['maxX'] and b['minX'] + pad < a['maxX'] and
            a['minY'] + pad < b['maxY'] and b['minY'] + pad < a['maxY'])

# 5a 文字带 vs 文字带（不同器件）
for a, b in itertools.combinations(refs, 2):
    for ka in ('labelUp', 'labelDn'):
        for kb in ('labelUp', 'labelDn'):
            if rect_overlap(inst[a][ka], inst[b][kb]):
                issues.append(f"LABEL_LABEL {a}.{ka} x {b}.{kb}")
# 5b 文字带压到别的器件本体
for a, b in itertools.combinations(refs, 2):
    for ka in ('labelUp', 'labelDn'):
        if rect_overlap(inst[a][ka], inst[b]['bbox']):
            issues.append(f"LABEL_BODY {a}.{ka} 压在 {b} 本体上")
# 5c 文字带压到导线（桩线水平/垂直穿带）
def seg_hits_rect(s, r):
    x1, y1, x2, y2 = s['x1'], s['y1'], s['x2'], s['y2']
    if y1 == y2:
        return (r['minY'] < y1 < r['maxY']) and (min(x1, x2) < r['maxX']) and (max(x1, x2) > r['minX'])
    if x1 == x2:
        return (r['minX'] < x1 < r['maxX']) and (min(y1, y2) < r['maxY']) and (max(y1, y2) > r['minY'])
    return False
for ref, o in inst.items():
    for s in stubs:
        if s['ref'] == ref:
            continue
        for ka in ('labelUp', 'labelDn'):
            if seg_hits_rect(s, o[ka]):
                issues.append(f"LABEL_WIRE {ref}.{ka} x {s['ref']}.{s['pin']}({s['net']})")

plan = dict(components=[{k: inst[r][k] for k in ('ref', 'key', 'name', 'lcsc', 'x', 'y', 'bodyRel')} for r in refs],
            stubs=[{k: s[k] for k in ('ref', 'pin', 'net', 'x1', 'y1', 'x2', 'y2')} for s in stubs],
            nets={n: len(v) for n, v in NETS.items()},
            orphan=orphan, unused=unused, issues=issues)
json.dump(plan, open(r'D:/666Workplace/LCEDA-Pro/design/uno-plan.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

print('器件', len(inst), '桩线', len(stubs), '网络', len(NETS))
print('未连接引脚', len(unused), unused)
print('表内异常', orphan)
print('问题数', len(issues))
for i in issues: print('  ', i)
