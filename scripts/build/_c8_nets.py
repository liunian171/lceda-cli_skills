# -*- coding: utf-8 -*-
import json
from collections import defaultdict
ROOT = 'D:/666Workplace/LCEDA-Pro/'
plan = json.load(open(ROOT + 'design/uno-multipage-plan-v5.json'))
for pg in plan['pages']:
    for cl in pg['clusters']:
        if cl['id'] != 8:
            continue
        nets = defaultdict(list)
        for s in pg['stubs']:
            if s['ref'] in cl['members']:
                nets[s['net']].append((s['ref'], s['pin'], s['x1'], s['y1']))
        print('cluster8 net map:')
        for n, pins in sorted(nets.items()):
            refs = sorted(set(p[0] for p in pins))
            if len(pins) >= 2:
                print('  %-8s %s' % (n, [(p[0] + '.' + p[1], p[2], p[3]) for p in sorted(pins)]))
        print('single-pin nets count:', sum(1 for n, p in nets.items() if len(p) == 1))
        for n, p in sorted(nets.items()):
            if len(p) == 1:
                print('  kept', p[0][0] + '.' + p[0][1], n, p[0][2], p[0][3])
