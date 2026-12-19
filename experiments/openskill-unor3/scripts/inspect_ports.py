import json, sys

recs = []
cur = None
for line in open(sys.argv[1], encoding='utf-8'):
    line = line.strip()
    if '||' not in line:
        continue
    o, i = line.split('||', 1)
    if i.endswith('|'):
        i = i[:-1]
    try:
        o = json.loads(o)
        d = json.loads(i) if i else ''
    except Exception:
        continue
    if o.get('type') == 'DOCHEAD':
        cur = {'head': json.loads(i), 'recs': {}}
        recs.append(cur)
    elif cur is not None:
        k = (o.get('type'), o.get('id', o.get('type')))
        tk = o.get('ticket', 0)
        if k not in cur['recs'] or tk >= cur['recs'][k][0]:
            cur['recs'][k] = (tk, d)

# raw records of Netport-BI symbol and Power-5V
for doc in recs:
    if doc['head'].get('docType') != 'SYMBOL':
        continue
    m = doc['recs'].get(('META', 'META'), (0, {}))[1]
    t = m.get('title')
    if t in ('Netport-BI', 'Power-5V', 'Ground-GND'):
        print('=== SYMBOL', t, doc['head']['uuid'])
        for (tt, rid), (tk, v) in doc['recs'].items():
            if tt in ('PIN', 'PART'):
                print('  ', tt, rid, json.dumps(v, ensure_ascii=False)[:260])

for doc in recs:
    if doc['head'].get('docType') != 'SCH_PAGE':
        continue
    m = doc['recs'].get(('META', 'META'), (0, {}))[1]
    if m.get('title') != '1_UNO_R3':
        continue
    comps = {rid: v for (t, rid), (tk, v) in doc['recs'].items() if t == 'COMPONENT'}
    attrs = {}
    for (t, rid), (tk, v) in doc['recs'].items():
        if t == 'ATTR' and isinstance(v, dict) and v.get('parentId') in comps:
            attrs.setdefault(v['parentId'], {})[v.get('key')] = v.get('value')
    want = sys.argv[2].split(',')
    shown = 0
    for cid, a in attrs.items():
        net = a.get('Net')
        if net in want:
            c = comps[cid]
            print('COMP', cid, 'net', net, 'x', c.get('x'), 'y', c.get('y'), 'rot', c.get('rotation'), '| attrs Sample:', {k: str(v)[:70] for k, v in a.items() if k in ('Symbol', 'Device', 'Name', 'Net')})
            shown += 1
    print('shown', shown)
    # print one full component raw + its attrs
    for cid, c in comps.items():
        a = attrs.get(cid, {})
        if a.get('Net') == want[0]:
            print('RAW COMP', json.dumps(c, ensure_ascii=False)[:600])
            print('RAW ATTRS', json.dumps(a, ensure_ascii=False)[:900])
            break
