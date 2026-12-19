# -*- coding: utf-8 -*-
"""k230d_analyze.py —— 读 design/k230d/dump-all.json，产出 design/k230d/analysis.json 与可读摘要。
只读分析，不改工程。用法: python scripts/audit/k230d_analyze.py [--show P02]
"""
import argparse, collections, io, json, os, sys

ROOT = 'D:/666Workplace/LCEDA-Pro/'
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
PAGE_NAMES = {
    'P01': 'Power Architecture Block', 'P02': 'Power SUPPLY USB AND PIN', 'P03': 'Power SUPPLY 8-24V',
    'P04': 'Power-0V8-1V1-1V8-3V3', 'P05': 'K230D BOOT', 'P06': 'K230D GPIO',
    'P07': 'K230D GPIO PINOUT', 'P08': 'K230D POWER', 'P09': 'INT_LPDDR4', 'P10': 'CSI INTERFACE',
    'P11': 'DSI INTERFACE AND TP', 'P12': 'WIFI', 'P13': 'DBG AUDIO KEY LED', 'P14': 'TF CARD OR SDNAND',
    'P15': 'FAN AND BEEP', 'P16': 'Screw Holes',
}


def build():
    d = json.load(open(ROOT + 'design/k230d/dump-all.json', encoding='utf-8'))['value']['pages']
    out = {}
    for tag in PAGE_NAMES:
        p = d[tag]
        attrs_by_parent = collections.defaultdict(list)
        for a in p['attrs']:
            attrs_by_parent[a['parent']].append(a)
        comp_attr = lambda cid: {a['key']: a for a in attrs_by_parent.get(cid, []) if a['parentKind'] == 'comp'}

        parts, flags, ports, shorts = [], [], [], []
        for c in p['comps']:
            if c['ctype'] == 'sheet':
                continue
            ca = comp_attr(c['id'])
            rec = {
                'id': c['id'], 'des': c['des'], 'x': c['x'], 'y': c['y'], 'rot': c['rot'], 'ctype': c['ctype'],
                'name_expr': c['name'], 'net': c['net'],
                'pins': [{'n': q['n'], 'name': q['name'], 'x': q['x'], 'y': q['y'], 'nc': q['nc']} for q in c['pins']],
            }
            if c['ctype'] == 'part':
                def av(k):
                    a = ca.get(k)
                    return a['val'] if a else None
                rec.update({
                    'val': av('Value'), 'mfrPart': av('Manufacturer Part'), 'mfr': av('Manufacturer'),
                    'sup': av('Supplier'), 'supId': av('Supplier Part') or c['supId'], 'mfrId': c['mfrId'],
                    'footprint': av('Footprint'), 'lcscName': av('LCSC Part Name'),
                    'desc': av('Description'), 'bom': av('Add into BOM'), 'pcb': av('Convert to PCB'),
                    'attrs': {k: {'v': a['val'], 'vvis': a['vvis'], 'kvis': a['kvis']} for k, a in ca.items()
                              if k not in ('Symbol', 'Footprint', 'Description', 'Device', 'Name', '3D Model',
                                           '3D Model Title', '3D Model Transform', 'Datasheet', 'Unique ID',
                                           'Reuse Block', 'Group ID', 'Channel ID', 'Relevance', 'PCB Layer')},
                })
                parts.append(rec)
            elif c['ctype'] == 'netflag':
                flags.append({'id': c['id'], 'net': c['name'], 'x': c['x'], 'y': c['y'], 'rot': c['rot'],
                              'net_attr_visible': ca.get('Global Net Name', {}).get('vvis'),
                              'pins': rec['pins']})
            elif c['ctype'] == 'netport':
                ports.append({'id': c['id'], 'net': c['name'], 'x': c['x'], 'y': c['y'], 'rot': c['rot'], 'pins': rec['pins']})
            elif c['ctype'] == 'short_symbol':
                shorts.append({'id': c['id'], 'name': c['name'], 'x': c['x'], 'y': c['y'], 'pins': rec['pins']})
            else:
                parts.append(rec)

        labels = []
        for a in p['attrs']:
            if a['key'] == 'Name' and a['parentKind'] == 'wire' and a['vvis'] is True:
                labels.append({'val': a['val'], 'x': a['x'], 'y': a['y'], 'rot': a['rot'], 'id': a['id']})
        labels.sort(key=lambda l: (round(l['y']), l['x']))
        netnames = collections.Counter(w['net'] for w in p['wires'] if w['net'])
        out[tag] = {
            'name': PAGE_NAMES[tag], 'parts': parts, 'flags': flags, 'ports': ports, 'shorts': shorts,
            'labels': labels, 'texts': p['texts'], 'rects': p['rects'],
            'wires': p['wires'], 'buses': p['buses'],
            'stats': {
                'parts': len(parts), 'flags': len(flags), 'ports': len(ports), 'shorts': len(shorts),
                'labels': len(labels), 'wires': len(p['wires']), 'texts': len(p['texts']), 'rects': len(p['rects']),
                'nc_pins': sum(1 for c in p['comps'] for q in c['pins'] if q['nc']),
                'wires_with_net': sum(1 for w in p['wires'] if w['net']),
                'wire_nets': dict(netnames),
                'flag_nets': dict(collections.Counter(f['net'] for f in flags)),
                'unique_wire_nets': sorted(set(w['net'] for w in p['wires'] if w['net'])),
            },
        }
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--show')
    a = ap.parse_args()
    out = build()
    json.dump(out, open(ROOT + 'design/k230d/analysis.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('WROTE design/k230d/analysis.json')
    if a.show:
        p = out[a.show]
        print('=====', a.show, p['name'], '=====')
        print('STATS', json.dumps(p['stats'], ensure_ascii=False))
        print('--- parts')
        for c in p['parts']:
            val = c.get('val') if c.get('val') not in (None, '') else c.get('mfrPart')
            nc = [q['n'] for q in c['pins'] if q['nc']]
            print(f"  {c['des']} | {val} | {c.get('mfrPart')} | fp={c.get('footprint')} | ({c['x']},{c['y']}) rot={c['rot']} | pins={len(c['pins'])} nc={nc} | {c.get('desc') or ''}")
        print('--- flags')
        for f in p['flags']:
            print('  ', f['net'], f['x'], f['y'], 'rot', f['rot'], 'visible', f['net_attr_visible'])
        print('--- ports')
        for f in p['ports']:
            print('  ', f)
        print('--- shorts')
        for f in p['shorts']:
            print('  ', f)
        print('--- visible net labels (Name on wire, visible)')
        for l in p['labels']:
            print('  ', l['val'], l['x'], l['y'], 'rot', l['rot'])
        print('--- texts')
        for t in p['texts']:
            print('  ', repr(t['content']), t['x'], t['y'], 'fs', t['fs'], 'bold', t['bold'], 'color', t['color'], 'rot', t['rot'])
        print('--- rects')
        for r in p['rects']:
            print('  ', r)
    else:
        for tag, p in out.items():
            s = p['stats']
            print(tag, p['name'], '| parts', s['parts'], 'flags', s['flags'], 'ports', s['ports'], 'shorts', s['shorts'],
                  'labels', s['labels'], 'wires', s['wires'], 'texts', s['texts'], 'rects', s['rects'], 'nc', s['nc_pins'])


if __name__ == '__main__':
    main()
