# -*- coding: utf-8 -*-
"""UNO R3 · 布局 v6（按「核心元件为主体、周边元件放核心引脚所朝一侧」重排）

规则来源（用户 2026-12-19）：
  「以核心元件为主体，其他元件的位置要放在核心元件引脚那一侧，比如引脚朝左，
    那么对应要连的元件也应该在核心元件左边，以此类推；布线前要先考虑元件摆放位置」

做法：核心元件位置不变或微调居中；把与核心相连的周边元件移到核心对应引脚的出线侧，
      能旋转 180° 让引脚面对核心的就旋转（电阻/电容/LED 均为 2 脚，旋转后引脚号交换，
      引脚-网络关系按几何位置重新读取，不按引脚号假设）。
      只移动/旋转元件与后续走线，框、标题、页名不变。
输出：
  design/uno-layout-v6-positions.json   —— 每个位号的新 (x,y,rotation)
  design/uno-mp-geom-v6-virtual.json    —— 新布局下的虚拟几何（器件+旋转后引脚+按新位置生成的桩线/标签），
                                           供 uno_route_layout_v6.py 当作基线几何使用
"""
import json, math, copy

ROOT = 'D:/666Workplace/LCEDA-Pro/'

# ref: (x, y, rotation) —— 所有锚点均为 10 的倍数（栅格硬约束）
V6 = {
    # ---- P1 c1 USB-C 输入：核心 J1 右移居中；R1~R4 移到 J1 左侧（J1 左引脚侧），并旋转 180° 使 pin1 朝右面对 J1
    'J1': (360, 380, 0),
    'R1': (200, 480, 180),
    'R2': (200, 420, 180),
    'R3': (200, 350, 180),
    'R4': (200, 290, 180),
    # ---- P1 c2 CH340C：U2 下移 90 居中；C1（CH_V3 左 pin）放左侧并旋转 180°；C6（+5V 右 pin）放右侧
    'U2': (860, 380, 0),
    'C1': (700, 470, 180),
    'C6': (1000, 420, 0),
    # ---- P2 c3 电源：U3 右移/下移居中；D1（+5V 右 pin）放左侧；C7（+3V3 左 pin）放左侧并旋转 180°
    'U3': (220, 420, 0),
    'D1': (110, 440, 0),
    'C7': (110, 340, 180),
    # ---- P2 c4 复位：SW1 居中；R5 放左侧（接左 RESET pin）旋转 180°；C5 放左侧（接左 RESET pin）
    'SW1': (480, 420, 0),
    'R5': (420, 430, 180),
    'C5': (420, 350, 0),
    # ---- P2 c5 状态指示：R6—LED1(rot180)—LED2(rot180)—R7(rot180) 横排，GND 脚朝中间相对
    'R6': (700, 390, 0),
    'LED1': (770, 390, 180),
    'LED2': (950, 390, 180),
    'R7': (1030, 400, 180),
    # ---- P3 c6 晶振：C3—Y1—C4 横排；C3 在 Y1 左侧并旋转 180°（XTAL1 朝右）；C4 在右侧（XTAL2 朝左）
    'C3': (90, 570, 180),
    'Y1': (150, 570, 0),
    'C4': (210, 570, 0),
    # ---- P3 c7 主控：U1 下移 20 居中；C8 放左侧并旋转 180°（+5V 朝右）；C2（AREF 右 pin）放右侧；C9（+5V 右 pin）放右侧
    'U1': (730, 580, 0),
    'C8': (450, 630, 180),
    'C2': (1020, 550, 0),
    'C9': (1020, 480, 0),
    # ---- P3 c8 排针：J2/J3/J4/J6 原本就都在 J5 左侧（J5 引脚全朝左），保持不动
    'J2': (450, 230, 0),
    'J3': (560, 230, 0),
    'J4': (680, 230, 0),
    'J5': (790, 230, 0),
    'J6': (580, 100, 0),
}

GEO = json.load(open(ROOT + 'design/uno-probeD.json', encoding='utf-8'))
GEO = GEO.get('value', GEO)['devs']
ref_key = {
    'J1': 'TYPEC', 'U2': 'U_USB', 'R1': 'R_22R', 'R2': 'R_22R', 'R3': 'R_5K1', 'R4': 'R_5K1',
    'D1': 'D_SS14', 'U3': 'U_LDO', 'C6': 'C_10U', 'C7': 'C_10U', 'C1': 'C_100N', 'C2': 'C_100N',
    'C8': 'C_100N', 'C9': 'C_100N', 'Y1': 'XTAL', 'C3': 'C_22P', 'C4': 'C_22P', 'R5': 'R_10K',
    'C5': 'C_100N', 'SW1': 'SW', 'LED1': 'LED_G', 'R6': 'R_1K', 'LED2': 'LED_Y', 'R7': 'R_1K',
    'U1': 'U_MCU', 'J2': 'HDR_8', 'J3': 'HDR_6', 'J4': 'HDR_8', 'J5': 'HDR_10', 'J6': 'HDR_2X3',
}

GEOM = json.load(open(ROOT + 'design/uno-mp-geom-now.json', encoding='utf-8'))['value']['pages']
PLAN = json.load(open(ROOT + 'design/uno-multipage-plan-v5.json', encoding='utf-8'))
SNAP = json.load(open(ROOT + 'design/snapshots/pre-reflow-v6.json', encoding='utf-8'))['value']
PROPS = json.load(open(ROOT + 'design/uno-comp-props.json', encoding='utf-8-sig'))['value']['pages']

pin_net = {}
for net, members in SNAP['netMap'].items():
    for m in members:
        assert m not in pin_net, m
        pin_net[m] = net

# 每个簇内各网络引脚数：>=2 的为簇内要重布的网，合成桩线只取 10（仅用于读取出线方向）；
# 簇内单脚网络（桩线+标签保留）仍取 60（跨簇/跨页同名网络不算簇内多脚，例如 UD_P 在 c1 只有 R1.2 一脚）。
member_cluster = {}
for pg in PLAN['pages']:
    for cl in pg['clusters']:
        for ref in cl['members']:
            member_cluster[ref] = (pg['tag'], cl['id'])
net_count = {}
for tag, gp in GEOM.items():
    for c in gp['comps']:
        ref = c.get('des')
        if not ref:
            continue
        for p in c['pins']:
            key = ref + '.' + p['n']
            if key in pin_net:
                ck = (member_cluster[ref], pin_net[key])
                net_count[ck] = net_count.get(ck, 0) + 1

# 属性相对锚点（来自 dump-comp-props：Designator / Name 的可见性、坐标与解析后的文字）
attr_specs = {}
for tag, rows in PROPS.items():
    for r in rows:
        ref = r['des']
        pick = r['pick']
        specs = []
        if pick.get('Designator') and pick['Designator'].get('vis'):
            a = pick['Designator']
            specs.append({'key': 'Designator', 'dx': a['x'] - r['x'], 'dy': a['y'] - r['y'], 'text': a['val']})
        if pick.get('Name') and pick['Name'].get('vis'):
            a = pick['Name']
            v = a['val']
            if v == '={Value}':
                v = pick['Value']['val']
            elif v == '={Manufacturer Part}':
                v = pick['Manufacturer Part']['val']
            specs.append({'key': 'Name', 'dx': a['x'] - r['x'], 'dy': a['y'] - r['y'], 'text': v})
        attr_specs[ref] = specs


def text_width(s):
    return sum(5.0 if ord(ch) < 128 else 6.0 for ch in s)


DIRS = {'L': (-1, 0), 'R': (1, 0), 'U': (0, 1), 'D': (0, -1)}
STUB = 60.0

# 原始出线方向：直接从基线桩线几何读取（J1.B5 这类 45° 相对锚点的引脚用几何方向最稳）
orig_dir = {}
for tag, gp in GEOM.items():
    pin_at = {}
    for c in gp['comps']:
        if not c.get('des'):
            continue
        for p in c['pins']:
            pin_at[(round(p['x'], 1), round(p['y'], 1))] = c['des'] + '.' + p['n']
    for w in gp['wires']:
        x1, y1, x2, y2 = w['segs'][0]
        k1 = pin_at.get((round(x1, 1), round(y1, 1)))
        k2 = pin_at.get((round(x2, 1), round(y2, 1)))
        if k1 and not k2:
            dx, dy = x2 - x1, y2 - y1
            key = k1
        elif k2 and not k1:
            dx, dy = x1 - x2, y1 - y2
            key = k2
        else:
            raise SystemExit('wire %s pin match ambiguous %s %s' % (w['id'], k1, k2))
        if abs(dx) >= abs(dy):
            orig_dir[key] = 'R' if dx > 0 else 'L'
        else:
            orig_dir[key] = 'U' if dy > 0 else 'D'
assert len(orig_dir) == 137, len(orig_dir)

out = {'meta': {'version': 'v6', 'rule': 'core-centric: peripherals placed on the side of the core pin they connect to',
                'stub_length': STUB}, 'pages': {}}
positions = {}
issues = []
for pg in PLAN['pages']:
    tag = pg['tag']
    gp = GEOM[tag]
    old_by_ref = {c['des']: c for c in gp['comps'] if c.get('des')}
    new_comps = []
    wires = []
    labels = []
    for ref, (nx, ny, rot) in V6.items():
        if ref not in old_by_ref:
            continue
        oc = old_by_ref[ref]
        assert oc['x'] % 10 == 0 and oc['y'] % 10 == 0
        assert nx % 10 == 0 and ny % 10 == 0
        positions[ref] = {'x': nx, 'y': ny, 'rot': rot}
        b = GEO[ref_key[ref]]['bbox']
        if rot == 180:
            bbox = [-b['maxX'], -b['maxY'], -b['minX'], -b['minY']]
        else:
            bbox = [b['minX'], b['minY'], b['maxX'], b['maxY']]
        pins = []
        for p in oc['pins']:
            dx = p['x'] - oc['x']; dy = p['y'] - oc['y']
            if rot == 180:
                dx, dy = -dx, -dy
            px, py = nx + dx, ny + dy
            pins.append({'n': p['n'], 'name': p.get('name'), 'x': round(px, 1), 'y': round(py, 1), 'nc': p.get('nc', False)})
            if p.get('nc'):
                continue
            key = ref + '.' + p['n']
            if key not in pin_net:
                issues.append('pin without net: ' + key); continue
            net = pin_net[key]
            d = orig_dir[key]
            if rot == 180:
                d = {'L': 'R', 'R': 'L', 'U': 'D', 'D': 'U'}[d]
            ux, uy = DIRS[d]
            stub_len = STUB if net_count[(member_cluster[ref], net)] == 1 else 10.0
            ex, ey = round(px + ux * stub_len, 1), round(py + uy * stub_len, 1)
            wid = 'syn:' + key
            wires.append({'id': wid, 'net': net, 'segs': [[px, py, ex, ey]]})
            labels.append({'id': 'synL:' + key, 'key': 'Name', 'text': net,
                           'x': round((px + ex) / 2, 1), 'y': round((py + ey) / 2, 1),
                           'rot': 0 if uy == 0 else 90, 'visible': True, 'parent': wid,
                           'parentKind': 'wire'})
        # text rects (actual attribute offsets; attribute orientation stays upright when rotating 180)
        trects = []
        for sp in attr_specs.get(ref, []):
            ax = nx + sp['dx']; ay = ny + sp['dy']
            trects.append([round(ax, 1), round(ay, 1), round(ax + text_width(sp['text']), 1), round(ay + 10.0, 1)])
        new_comps.append({'id': oc.get('id'), 'des': ref, 'name': oc.get('name'), 'x': nx, 'y': ny, 'rotation': rot,
                          'bbox': bbox, 'pins': pins, 'text_rects': trects})
    out['pages'][tag] = {'uuid': pg['uuid'], 'name': pg['name'], 'cur': {'uuid': pg['uuid'], 'name': pg['name']},
                         'comps': new_comps, 'wires': wires, 'labels': labels, 'rects': [], 'texts': []}

assert len(positions) == 30, len(positions)
assert not issues, issues
assert sum(len(p['wires']) for p in out['pages'].values()) == 137, sum(len(p['wires']) for p in out['pages'].values())
json.dump({'meta': out['meta'], 'positions': positions}, open(ROOT + 'design/uno-layout-v6-positions.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
json.dump(out, open(ROOT + 'design/uno-mp-geom-v6-virtual.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('positions', len(positions), 'virtual wires', sum(len(p['wires']) for p in out['pages'].values()))

# ---- 离线基本检查：框内、文字/本体不相交、引脚不重合 ----
for pg in PLAN['pages']:
    tag = pg['tag']
    vp = out['pages'][tag]
    comps = {c['des']: c for c in vp['comps']}
    for cl in pg['clusters']:
        bx0, by0, bx1, by1 = cl['box']
        for ref in cl['members']:
            c = comps[ref]
            b = c['bbox']
            x0, y0, x1, y1 = c['x'] + b[0], c['y'] + b[1], c['x'] + b[2], c['y'] + b[3]
            if not (x0 >= bx0 + 5 and y0 >= by0 + 5 and x1 <= bx1 - 5 and y1 <= by1 - 5):
                issues.append('%s c%d body out/too close: %s body=[%.1f,%.1f,%.1f,%.1f] box=%s' % (tag, cl['id'], ref, x0, y0, x1, y1, cl['box']))
            for tr in c['text_rects']:
                if not (tr[0] >= bx0 + 5 and tr[1] >= by0 + 5 and tr[2] <= bx1 - 5 and tr[3] <= by1 - 5):
                    issues.append('%s c%d text out/too close: %s %s box=%s' % (tag, cl['id'], ref, tr, cl['box']))
    # overlap bodies/texts between comps in same page
    refs = list(comps)
    for i in range(len(refs)):
        for j in range(i + 1, len(refs)):
            a, b = comps[refs[i]], comps[refs[j]]
            ab = [a['x'] + a['bbox'][0], a['y'] + a['bbox'][1], a['x'] + a['bbox'][2], a['y'] + a['bbox'][3]]
            bb = [b['x'] + b['bbox'][0], b['y'] + b['bbox'][1], b['x'] + b['bbox'][2], b['y'] + b['bbox'][3]]
            if ab[0] < bb[2] and bb[0] < ab[2] and ab[1] < bb[3] and bb[1] < ab[3]:
                issues.append('%s BODY_OVERLAP %s %s' % (tag, refs[i], refs[j]))
            for ta in a['text_rects']:
                for tb in b['text_rects']:
                    if ta[0] < tb[2] and tb[0] < ta[2] and ta[1] < tb[3] and tb[1] < ta[3]:
                        issues.append('%s TEXT_OVERLAP %s %s %s %s' % (tag, refs[i], refs[j], ta, tb))
            # text vs other body
            for ta in a['text_rects']:
                if ta[0] < bb[2] and bb[0] < ta[2] and ta[1] < bb[3] and bb[1] < ta[3]:
                    issues.append('%s TEXT_ON_BODY %s -> %s %s' % (tag, refs[i], refs[j], ta))
            for tb in b['text_rects']:
                if tb[0] < ab[2] and ab[0] < tb[2] and tb[1] < ab[3] and ab[1] < tb[3]:
                    issues.append('%s TEXT_ON_BODY %s -> %s %s' % (tag, refs[j], refs[i], tb))

print('issues:', len(issues))
for it in issues[:60]:
    print('  ', it)
