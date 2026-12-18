# -*- coding: utf-8 -*-
import json
from collections import defaultdict
ROOT = 'D:/666Workplace/LCEDA-Pro/'
G = json.load(open(ROOT + 'design/uno-mp-geom-now.json', encoding='utf-8'))['value']['pages']
PLAN = json.load(open(ROOT + 'design/uno-multipage-plan-v5.json'))
GEO = json.load(open(ROOT + 'design/uno-probeD.json'))
GEO = GEO.get('value', GEO)['devs']
ref_key = {
    'J1': 'TYPEC', 'U2': 'U_USB', 'R1': 'R_22R', 'R2': 'R_22R', 'R3': 'R_5K1', 'R4': 'R_5K1',
    'D1': 'D_SS14', 'U3': 'U_LDO', 'C6': 'C_10U', 'C7': 'C_10U', 'C1': 'C_100N', 'C2': 'C_100N',
    'C8': 'C_100N', 'C9': 'C_100N', 'Y1': 'XTAL', 'C3': 'C_22P', 'C4': 'C_22P', 'R5': 'R_10K',
    'C5': 'C_100N', 'SW1': 'SW', 'LED1': 'LED_G', 'R6': 'R_1K', 'LED2': 'LED_Y', 'R7': 'R_1K',
    'U1': 'U_MCU', 'J2': 'HDR_8', 'J3': 'HDR_6', 'J4': 'HDR_8', 'J5': 'HDR_10', 'J6': 'HDR_2X3',
}
for pg in PLAN['pages']:
    tag = pg['tag']
    gp = G[tag]
    comps = {c['des']: c for c in gp['comps'] if c.get('des')}
    print('======', tag, pg['name'])
    for cl in pg['clusters']:
        print('-- cluster', cl['id'], cl['name'], 'box', cl['box'])
        for r in cl['members']:
            c = comps[r]
            b = GEO[ref_key[r]]['bbox']
            x, y = c['x'], c['y']
            print('  %-5s at (%s,%s) body_off=[%.1f,%.1f,%.1f,%.1f]' % (
                r, x, y, b['minX'], b['minY'], b['maxX'], b['maxY']))
            for p in c['pins']:
                print('      pin %-6s (%6.1f,%6.1f) rel=(%+5.1f,%+5.1f) %s' % (
                    p['n'], p['x'], p['y'], p['x'] - x, p['y'] - y, 'NC' if p.get('nc') else ''))
