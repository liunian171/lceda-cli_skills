# -*- coding: utf-8 -*-
import json
from collections import defaultdict
ROOT = 'D:/666Workplace/LCEDA-Pro/'
plan = json.load(open(ROOT + 'design/uno-multipage-plan-v5.json'))
GEO = json.load(open(ROOT + 'design/uno-probeD.json'))
GEO = GEO.get('value', GEO)['devs']
ref_key = {
    'J1': 'TYPEC', 'U2': 'U_USB', 'R1': 'R_22R', 'R2': 'R_22R', 'R3': 'R_5K1', 'R4': 'R_5K1',
    'D1': 'D_SS14', 'U3': 'U_LDO', 'C6': 'C_10U', 'C7': 'C_10U', 'C1': 'C_100N', 'C2': 'C_100N',
    'C8': 'C_100N', 'C9': 'C_100N', 'Y1': 'XTAL', 'C3': 'C_22P', 'C4': 'C_22P', 'R5': 'R_10K',
    'C5': 'C_100N', 'SW1': 'SW', 'LED1': 'LED_G', 'R6': 'R_1K', 'LED2': 'LED_Y', 'R7': 'R_1K',
    'U1': 'U_MCU', 'J2': 'HDR_8', 'J3': 'HDR_6', 'J4': 'HDR_8', 'J5': 'HDR_10', 'J6': 'HDR_2X3',
}
for pg in plan['pages']:
    print('======', pg['tag'], pg['name'])
    comps = {c['ref']: (c['x'], c['y']) for c in pg['components']}
    stubs = pg['stubs']
    byref = defaultdict(list)
    for s in stubs:
        byref[s['ref']].append(s)
    for c in pg['clusters']:
        print('-- cluster', c['id'], c['name'], 'box', c['box'])
        for r in c['members']:
            x, y = comps[r]
            b = GEO[ref_key[r]]['bbox']
            bb = [round(x + b['minX'], 1), round(y + b['minY'], 1), round(x + b['maxX'], 1), round(y + b['maxY'], 1)]
            w = b['maxX'] - b['minX']; h = b['maxY'] - b['minY']
            dirs = defaultdict(list)
            for s in byref[r]:
                dx = round((s['x2'] - s['x1']) / 60.0); dy = round((s['y2'] - s['y1']) / 60.0)
                d = 'R' if dx > 0 else 'L' if dx < 0 else 'U' if dy > 0 else 'D'
                dirs[(d, s['net'])].append(s['pin'])
            print('  %-5s pos=(%s,%s) body=%s w=%.0f h=%.0f pins=%d' % (r, x, y, bb, w, h, len(byref[r])))
            for (d, net), pins in sorted(dirs.items()):
                print('      %s %-8s %s' % (d, net, pins))
