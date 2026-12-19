# -*- coding: utf-8 -*-
"""K230D 参考工程统计（只读）：从 dump-all.json / netlist.json / analysis.json 汇总报告用数字。
用法: python scripts/audit/k230d_stats.py
输出: design/k230d/stats.json + 控制台摘要
"""
import json, collections, re, io, sys, os

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
D = os.path.join(ROOT, 'design', 'k230d')

dump = json.load(open(os.path.join(D, 'dump-all.json'), encoding='utf-8'))['value']['pages']
ana = json.load(open(os.path.join(D, 'analysis.json'), encoding='utf-8'))
nl = json.load(open(os.path.join(D, 'netlist.json'), encoding='utf-8'))['value']
j = json.loads(nl['jlceda'])
comps = j['components']

nets = collections.defaultdict(list)
for uid, c in comps.items():
    des = c['props'].get('Designator')
    for pn, p in c['pinInfoMap'].items():
        nets[p.get('net')].append((des, pn, p.get('name')))
named = {n: v for n, v in nets.items() if n}
auto = sorted(n for n in named if n.startswith('$'))
desc = sorted(n for n in named if not n.startswith('$'))

out = {}
out['netlist'] = {
    'components': len(comps),
    'pins_total': sum(len(v) for v in nets.values()),
    'pins_no_net': len(nets.get('', [])) + len(nets.get(None, [])),
    'nets_named': len(named),
    'nets_auto': len(auto),
    'nets_descriptive': len(desc),
    'single_pin_nets': sum(1 for n, v in named.items() if len(v) == 1),
    'top_nets': sorted(((len(v), n) for n, v in named.items()), reverse=True)[:20],
    'ground_nets': {n: len(v) for n, v in named.items() if 'GND' in n or n == 'AGND'},
    'power_nets': {n: len(v) for n, v in named.items() if re.match(r'^(VDD|PRE_VDD|USB5V|PIN5V|8V|DSI_VCC|AVDD|VAA|DDR_VREF|ADC_1V8)', n)},
    'lowercase_nets': [n for n in named if n != n.upper()],
    'special_char_nets': [n for n in named if re.search(r'[^A-Z0-9_+\-/]', n)],
    'longest_nets': sorted(named, key=len)[-5:],
    'auto_net_examples': [(n, named[n]) for n in auto[:6]],
}

# 0 ohm resistors / NC parts
zero = []
ncparts = []
for uid, c in comps.items():
    p = c['props']; v = p.get('Value'); des = p.get('Designator')
    if v and re.match(r'^(NC/)?0Ω$', str(v).strip()):
        zero.append((des, v))
    if v and 'NC' in str(v):
        ncparts.append((des, v, p.get('Manufacturer Part')))
out['zero_ohm'] = zero
out['nc_value_parts'] = ncparts
out['supplier_part'] = {'with': sum(1 for c in comps.values() if c['props'].get('Supplier Part')),
                        'without': sum(1 for c in comps.values() if not c['props'].get('Supplier Part'))}

# test points
tps = {}
for uid, c in comps.items():
    p = c['props']; des = p.get('Designator')
    if des and des.startswith('TP'):
        tps[des] = [q.get('net') for q in c['pinInfoMap'].values()]
out['test_points'] = tps

# ground tie resistors
ties = []
for uid, c in comps.items():
    p = c['props']; des = p.get('Designator')
    if des and des.startswith(('R', 'L')):
        ns = [q.get('net') for q in c['pinInfoMap'].values()]
        if any(n and 'GND' in n for n in ns) and any(n and 'GND' not in n for n in ns):
            ties.append((des, p.get('Value'), ns))
out['ground_ties'] = ties

# per page
pages = {}
for tag, p in ana.items():
    pp = dump[tag]
    pages[tag] = {
        'name': p['name'],
        'parts': len(pp['comps']), 'wires': len(pp['wires']), 'labels': len(p['labels']),
        'flags': len(p['flags']), 'ports': len(p['ports']), 'shorts': len(p['shorts']),
        'texts': len(pp['texts']), 'rects': len(pp['rects']), 'polygons': len(pp['polygons']),
        'nc_pins': sum(1 for c in pp['comps'] for pin in c['pins'] if pin.get('nc')),
    }
out['pages'] = pages
out['totals'] = {k: sum(v[k] for v in pages.values()) for k in ('parts', 'wires', 'labels', 'flags', 'ports', 'shorts', 'texts', 'rects', 'polygons', 'nc_pins')}
out['flags_counter'] = collections.Counter(f['net'] for p in ana.values() for f in p['flags']).most_common()

json.dump(out, open(os.path.join(D, 'stats.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

print('== netlist =='); print({k: v for k, v in out['netlist'].items() if k not in ('top_nets', 'auto_net_examples')})
print('auto nets', out['netlist']['nets_auto'], '/', out['netlist']['nets_named'])
print('== zero ohm:', len(zero), zero)
print('== NC value parts:', ncparts)
print('== supplier:', out['supplier_part'])
print('== test points:', len(tps))
print('== ground ties:', ties)
print('== totals:', out['totals'])
print('== pages:')
for t, v in pages.items(): print('  ', t, v)
print('== flags:', out['flags_counter'])
