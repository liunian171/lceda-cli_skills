# -*- coding: utf-8 -*-
"""离线校验路由方案 design/uno-route-plan-v6.json（只读计算，不碰工程）"""
import json, math, itertools
from collections import defaultdict

ROOT = 'D:/666Workplace/LCEDA-Pro/'
PLAN = json.load(open(ROOT + 'design/uno-route-plan-v6.json', encoding='utf-8'))
GEOM = json.load(open(ROOT + 'design/uno-mp-geom-v6-virtual.json', encoding='utf-8'))['pages']
GEO = json.load(open(ROOT + 'design/uno-probeD.json', encoding='utf-8'))
GEO = GEO.get('value', GEO)['devs']
ref_key = {
    'J1': 'TYPEC', 'U2': 'U_USB', 'R1': 'R_22R', 'R2': 'R_22R', 'R3': 'R_5K1', 'R4': 'R_5K1',
    'D1': 'D_SS14', 'U3': 'U_LDO', 'C6': 'C_10U', 'C7': 'C_10U', 'C1': 'C_100N', 'C2': 'C_100N',
    'C8': 'C_100N', 'C9': 'C_100N', 'Y1': 'XTAL', 'C3': 'C_22P', 'C4': 'C_22P', 'R5': 'R_10K',
    'C5': 'C_100N', 'SW1': 'SW', 'LED1': 'LED_G', 'R6': 'R_1K', 'LED2': 'LED_Y', 'R7': 'R_1K',
    'U1': 'U_MCU', 'J2': 'HDR_8', 'J3': 'HDR_6', 'J4': 'HDR_8', 'J5': 'HDR_10', 'J6': 'HDR_2X3',
}

issues = []
crossings = []
stats = []

for tag, pg in PLAN['pages'].items():
    gp = GEOM[tag]
    comps = {c['des']: c for c in gp['comps'] if c.get('des')}
    for cl in pg['clusters']:
        box = cl['box']
        segs = []  # {net, owner, seg, kind}
        for r in cl['route_segs']:
            segs.append({'net': r['net'], 'owner': r['owner'], 'seg': r['seg']})
        for k in cl['kept_segs']:
            segs.append({'net': k['net'], 'owner': k['owner'], 'seg': k['seg']})
        # 1) ortho + in box
        for s in segs:
            x1, y1, x2, y2 = s['seg']
            if not (abs(x1 - x2) < 1e-6 or abs(y1 - y2) < 1e-6) or (abs(x1 - x2) < 1e-6 and abs(y1 - y2) < 1e-6):
                issues.append('%s c%d non-ortho/zero seg %s' % (tag, cl['cluster'], s['seg']))
            if not (box[0] + 5 - 1e-6 <= min(x1, x2) and max(x1, x2) <= box[2] - 5 + 1e-6 and
                    box[1] + 5 - 1e-6 <= min(y1, y2) and max(y1, y2) <= box[3] - 5 + 1e-6):
                issues.append('%s c%d seg out of box %s' % (tag, cl['cluster'], s['seg']))
        # 2) edge overlap between distinct owners
        edge_owner = {}
        for s in segs:
            x1, y1, x2, y2 = s['seg']
            if y1 == y2:
                for x in range(int(min(x1, x2)), int(max(x1, x2)), 5):
                    k = ('H', x, y1)
                    if k in edge_owner and edge_owner[k] != s['owner']:
                        issues.append('%s c%d edge overlap %s: %s vs %s' % (tag, cl['cluster'], k, edge_owner[k], s['owner']))
                    edge_owner[k] = s['owner']
            else:
                for y in range(int(min(y1, y2)), int(max(y1, y2)), 5):
                    k = ('V', x1, y)
                    if k in edge_owner and edge_owner[k] != s['owner']:
                        issues.append('%s c%d edge overlap %s: %s vs %s' % (tag, cl['cluster'], k, edge_owner[k], s['owner']))
                    edge_owner[k] = s['owner']
        # 3) crossing/contact vertices
        vocc = defaultdict(set)
        for s in segs:
            x1, y1, x2, y2 = s['seg']
            if y1 == y2:
                for x in range(int(min(x1, x2)), int(max(x1, x2)) + 1, 5):
                    vocc[(x, y1)].add(s['owner'])
            else:
                for y in range(int(min(y1, y2)), int(max(y1, y2)) + 1, 5):
                    vocc[(x1, y)].add(s['owner'])
        for (x, y), owners in vocc.items():
            if len(owners) > 2:
                issues.append('%s c%d vertex multi-owner %s %s' % (tag, cl['cluster'], (x, y), owners))
            elif len(owners) == 2:
                o1, o2 = sorted(owners)
                # 判断是否纯十字：o1 水平直通、o2 竖直直通（或反之）
                def hedges(o):
                    return (edge_owner.get(('H', x - 5, y)) == o, edge_owner.get(('H', x, y)) == o)
                def vedges(o):
                    return (edge_owner.get(('V', x, y - 5)) == o, edge_owner.get(('V', x, y)) == o)
                h1, h2 = hedges(o1), hedges(o2)
                v1, v2 = vedges(o1), vedges(o2)
                if (h1 == (True, True) and v2 == (True, True) and h2 == (False, False) and v1 == (False, False)) or \
                   (h2 == (True, True) and v1 == (True, True) and h1 == (False, False) and v2 == (False, False)):
                    crossings.append({'cluster': cl['cluster'], 'at': [x, y], 'o1': o1, 'o2': o2})
                else:
                    issues.append('%s c%d invalid contact at %s owners=%s h1=%s h2=%s v1=%s v2=%s' % (
                        tag, cl['cluster'], (x, y), owners, h1, h2, v1, v2))
        # 4) pins: no contact with foreign pins / segments passing interior of pins
        pins = []
        for ref in [c['des'] for c in gp['comps'] if c.get('des') and
                    box[0] <= c['x'] <= box[2] and box[1] <= c['y'] <= box[3]]:
            c = comps[ref]
            for p in c['pins']:
                pins.append((ref + '.' + p['n'], p['x'], p['y'], None))
        # build pin->net using original geom wires
        pin_net = {}
        for w in gp['wires']:
            x1, y1, x2, y2 = w['segs'][0]
            for (px, py) in ((x1, y1), (x2, y2)):
                for (name, x, y, _) in pins:
                    if abs(x - px) < 1e-6 and abs(y - py) < 1e-6:
                        pin_net[name] = w['net']
        for (name, x, y, _) in pins:
            pn = pin_net.get(name)
            # find segments touching this pin
            touch = [s for s in segs if abs(s['seg'][0] - x) < 1e-6 and abs(s['seg'][1] - y) < 1e-6 or
                     abs(s['seg'][2] - x) < 1e-6 and abs(s['seg'][3] - y) < 1e-6]
            if pn is None:
                if touch:
                    issues.append('%s c%d NC pin touched %s by %s' % (tag, cl['cluster'], name, [t['owner'] for t in touch]))
                continue
            for t in touch:
                if t['net'] != pn:
                    issues.append('%s c%d foreign net touches pin %s: %s' % (tag, cl['cluster'], name, t['net']))
            # segments whose interior passes through pin
            for s in segs:
                x1, y1, x2, y2 = s['seg']
                if y1 == y2 == y and min(x1, x2) < x < max(x1, x2):
                    issues.append('%s c%d pin %s on interior of %s' % (tag, cl['cluster'], name, s['owner']))
                if x1 == x2 == x and min(y1, y2) < y < max(y1, y2):
                    issues.append('%s c%d pin %s on interior of %s' % (tag, cl['cluster'], name, s['owner']))
        # 5) route segments vs bodies / bands (distance)
        for s in segs:
            if s['owner'].startswith('KEEP'):
                continue
            x1, y1, x2, y2 = s['seg']
            for ref in [r for r in ref_key if r in comps and box[0] <= comps[r]['x'] <= box[2]]:
                c = comps[ref]
                b = c.get('bbox') or GEO[ref_key[ref]]['bbox']
                if isinstance(b, dict):
                    bx0, bx1 = c['x'] + b['minX'], c['x'] + b['maxX']
                    by0, by1 = c['y'] + b['minY'], c['y'] + b['maxY']
                else:
                    bx0, bx1 = c['x'] + b[0], c['x'] + b[2]
                    by0, by1 = c['y'] + b[1], c['y'] + b[3]
                # body distance (strict overlap)
                if y1 == y2:
                    if by0 < y1 < by1 and max(min(x1, x2), bx0) < min(max(x1, x2), bx1):
                        issues.append('%s c%d route %s hits body %s' % (tag, cl['cluster'], s['net'], ref))
                else:
                    if bx0 < x1 < bx1 and max(min(y1, y2), by0) < min(max(y1, y2), by1):
                        issues.append('%s c%d route %s hits body %s' % (tag, cl['cluster'], s['net'], ref))
                for tr in c.get('text_rects', []):
                    tx0, ty0, tx1, ty1 = tr
                    if y1 == y2:
                        if ty0 < y1 < ty1 and max(min(x1, x2), tx0) < min(max(x1, x2), tx1):
                            issues.append('%s c%d route %s hits text %s %s' % (tag, cl['cluster'], s['net'], ref, tr))
                    else:
                        if tx0 < x1 < tx1 and max(min(y1, y2), ty0) < min(max(y1, y2), ty1):
                            issues.append('%s c%d route %s hits text %s %s' % (tag, cl['cluster'], s['net'], ref, tr))
        # 6) routed nets connectivity check: every pin in routed group connected by tree
        # (check by union-find over segment endpoints + geometric touches)
        for net in cl['routed_nets']:
            nsegs = [s['seg'] for s in cl['route_segs'] if s['net'] == net]
            # collect all vertices; connect segment endpoints; also T joints (vertex on segment)
            # simple: build graph of grid points covered by net segments via edges
            edges = set()
            for x1, y1, x2, y2 in nsegs:
                if y1 == y2:
                    for x in range(int(min(x1, x2)), int(max(x1, x2)), 5):
                        edges.add(((x, y1), (x + 5, y1)))
                else:
                    for y in range(int(min(y1, y2)), int(max(y1, y2)), 5):
                        edges.add(((x1, y), (x1, y + 5)))
            adj = defaultdict(set)
            for a, b in edges:
                adj[a].add(b); adj[b].add(a)
            netpins = [p for p in cl['route_calls'] if p['net'] == net][0]['pins']
            coords = []
            for nm in netpins:
                ref, pn = nm.split('.', 1)
                for p in comps[ref]['pins']:
                    if p['n'] == pn:
                        coords.append((p['x'], p['y']))
            # flood from first
            if not coords:
                issues.append('%s c%d net %s no pins' % (tag, cl['cluster'], net)); continue
            q = [coords[0]]; seen = {coords[0]}
            while q:
                v = q.pop()
                for w in adj[v]:
                    if w not in seen:
                        seen.add(w); q.append(w)
            for c0 in coords[1:]:
                if c0 not in seen:
                    issues.append('%s c%d net %s pin %s disconnected in tree' % (tag, cl['cluster'], net, c0))
        stats.append({'tag': tag, 'cluster': cl['cluster'], 'routed': len(cl['routed_nets']),
                      'kept': len(cl['kept_segs']), 'crossings': sum(1 for c in crossings if c['cluster'] == cl['cluster'])})

print('issues:', len(issues))
for i in issues[:40]:
    print('  ', i)
print('crossings:', len(crossings))
for c in crossings:
    print('  ', c)
print('stats:', json.dumps(stats, ensure_ascii=False))
