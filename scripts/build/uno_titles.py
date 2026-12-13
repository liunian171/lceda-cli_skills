#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""功能块标题自动避让：在器件本体 / 位号值文字带 / 桩线 之外找最近的空地放标题
输入 design/uno-plan.json；输出 design/uno-titles.json（可直接喂给 uno-r3-titles.js）
"""
import json, itertools, unicodedata

PLAN = json.load(open(r'D:/666Workplace/LCEDA-Pro/design/uno-plan.json', encoding='utf-8'))
COMPS = PLAN['components']
STUBS = PLAN['stubs']

LB_H = 12
LB_LIFT = 2
FS = 14          # 标题字号
TH = 18          # 标题文字带高度
MARGIN = 6       # 文字带与图形的最小间距

def rect_of(c):
    bb = c['bodyRel']
    return dict(minX=c['x'] + bb[0], minY=c['y'] + bb[1],
                maxX=c['x'] + bb[2], maxY=c['y'] + bb[3])

BODIES = [(c['ref'], rect_of(c)) for c in COMPS]
BANDS = []
for c in COMPS:
    r = rect_of(c)
    w = max(40, (r['maxX'] - r['minX']) + 20)
    cx = (r['minX'] + r['maxX']) / 2.0
    BANDS.append((c['ref'] + '.up', dict(minX=cx - w / 2, maxX=cx + w / 2,
                                        minY=r['maxY'] + LB_LIFT, maxY=r['maxY'] + LB_LIFT + LB_H)))
    BANDS.append((c['ref'] + '.dn', dict(minX=cx - w / 2, maxX=cx + w / 2,
                                        minY=r['minY'] - LB_LIFT - LB_H, maxY=r['minY'] - LB_LIFT)))

def text_w(s):
    w = 0
    for ch in s:
        w += FS if unicodedata.east_asian_width(ch) in ('W', 'F') else FS * 0.55
    return w

def text_rect(x, y, s):
    w = text_w(s)
    return dict(minX=x, maxX=x + w, minY=y - TH * 0.25, maxY=y + TH * 0.75, w=w)

def hit(a, b, pad=MARGIN):
    return (a['minX'] - pad < b['maxX'] and b['minX'] - pad < a['maxX'] and
            a['minY'] - pad < b['maxY'] and b['minY'] - pad < a['maxY'])

def seg_hits(r, s):
    x1, y1, x2, y2 = s['x1'], s['y1'], s['x2'], s['y2']
    if y1 == y2:
        return (r['minY'] < y1 < r['maxY']) and (min(x1, x2) < r['maxX']) and (max(x1, x2) > r['minX'])
    return (r['minX'] < x1 < r['maxX']) and (min(y1, y2) < r['maxY']) and (max(y1, y2) > r['minY'])

def clear(r):
    for name, b in BODIES:
        if hit(r, b): return False
    for name, b in BANDS:
        if hit(r, b): return False
    for s in STUBS:
        if seg_hits(r, s): return False
    if r['minX'] < 12 or r['minY'] < 12 or r['maxX'] > 1158 or r['maxY'] > 812: return False
    return True

# 每个功能块：(编号+名称, 参考器件 ref, 偏好放在该器件的哪个方位)
BLOCKS = [
    ('1  USB-C 输入',            'J1',   'above-left'),
    ('2  CH340C USB-UART',       'U2',   'above'),
    ('3  5V / 3.3V 电源',        'U3',   'left'),
    ('4  UNO R3 排针',           'J5',   'above'),
    ('5  ATmega328P-AU 主控',    'U1',   'above'),
    ('6  复位 / 16MHz 晶振',      'Y1',   'left'),
    ('7  MCU 去耦',              'C2',   'left'),
    ('8  状态指示',              'LED1', 'left'),
]

placed = []
out = []
for label, ref, pref in BLOCKS:
    r = dict(BODIES)[ref]
    best = None
    for dy in range(4, 260, 6):
        for dx in range(-260, 300, 8):
            if pref == 'above':
                x = int((r['minX'] + r['maxX']) / 2 - text_w(label) / 2) + dx
                y = int(r['maxY']) + dy
            elif pref == 'above-left':
                x = int(r['minX']) + dx
                y = int(r['maxY']) + dy
            elif pref == 'left':
                x = int(r['minX']) - int(text_w(label)) - 12 + dx
                y = int((r['minY'] + r['maxY']) / 2) + dy
            else:
                continue
            t = text_rect(x, y, label)
            if not clear(t):
                continue
            # 不压已放标题
            if any(hit(t, p, 4) for p in placed):
                continue
            cost = abs(dy) * 2 + abs(dx)
            if best is None or cost < best[0]:
                best = (cost, x, y)
        if best and dy > 60:
            break
    if best is None:
        out.append({'label': label, 'ok': False})
        continue
    _, x, y = best
    placed.append(text_rect(x, y, label))
    out.append({'label': label, 'ok': True, 'x': x, 'y': y})

json.dump(out, open(r'D:/666Workplace/LCEDA-Pro/design/uno-titles.json', 'w', encoding='utf-8'),
          ensure_ascii=False, indent=1)
for o in out:
    print(('OK  ' if o['ok'] else 'FAIL'), o['label'], '' if not o['ok'] else f"@ ({o['x']},{o['y']})")
