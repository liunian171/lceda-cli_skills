import json, sys
path = sys.argv[1]
docs = {}
cur = None
for line in open(path, encoding='utf-8'):
    line = line.strip()
    if not line or '||' not in line:
        continue
    a, b = line.split('||', 1)
    if b.endswith('|'):
        b = b[:-1]
    o = json.loads(a)
    i = json.loads(b) if b else ''
    if o['type'] == 'DOCHEAD':
        cur = i
        continue
    docs[(o['type'], o.get('id'))] = (o.get('ticket'), i)
comps = {rid: d for (t, rid), (tk, d) in docs.items() if t == 'COMPONENT'}
for rid, d in comps.items():
    attrs = [(tk, a) for (t, p), (tk, a) in docs.items() if t == 'ATTR' and a.get('parentId') == rid]
    des = [a for tk, a in attrs if a.get('key') == 'Designator']
    if not des:
        print('COMP', rid, '(no designator) attrs', len(attrs), 'x', d.get('x'), 'y', d.get('y'))
        continue
    print('COMP', rid, 'x', d.get('x'), 'y', d.get('y'), 'rot', d.get('rotation'), 'attrs', len(attrs))
    for tk, a in sorted(attrs, key=lambda z: z[0]):
        k = a.get('key')
        if k in ('Designator', 'Name', 'Symbol', 'Net', 'Global Net Name'):
            print('   ', tk, k, '| v', str(a.get('value'))[:26], '| x', a.get('x'), 'y', a.get('y'), 'rot', a.get('rotation'), 'fs', a.get('fontSize'), 'align', a.get('align'), 'vc', a.get('valueVisible'), 'kc', a.get('keyVisible'), 'color', a.get('color'), 'bold', a.get('fontWeight'), 'ff', a.get('fontFamily'))
    vis = [(a.get('key'), a.get('valueVisible')) for tk, a in attrs if a.get('valueVisible')]
    print('    visible:', vis[:10])
    # first attr full
    tk, a = sorted(attrs, key=lambda z: z[0])[0]
    print('    first attr sample:', json.dumps(a, ensure_ascii=False)[:400])
