import json, sys, collections

p = sys.argv[1]
docs = []
cur = None
for line in open(p, encoding='utf-8'):
    line = line.strip()
    if not line or '||' not in line:
        continue
    o, i = line.split('||', 1)
    if i.endswith('|'):
        i = i[:-1]
    try:
        o = json.loads(o)
    except Exception:
        continue
    if o.get('type') == 'DOCHEAD':
        cur = {'head': json.loads(i), 'recs': {}}
        docs.append(cur)
    elif cur is not None:
        k = (o.get('type'), o.get('id', o.get('type')))
        tk = o.get('ticket', 0)
        try:
            d = json.loads(i) if i else ''
        except Exception:
            d = i
        if k not in cur['recs'] or tk >= cur['recs'][k][0]:
            cur['recs'][k] = (tk, d)

print('docs', len(docs))
for d in docs:
    h = d['head']
    if h.get('docType') == 'SYMBOL':
        meta = d['recs'].get(('META', 'META'), (0, {}))[1]
        title = str(meta.get('title', ''))
        ts = collections.Counter(t for t, rid in d['recs'].keys())
        xs = []
        ys = []
        for (t, rid), (tk, v) in d['recs'].items():
            if not isinstance(v, dict):
                continue
            for k in ('dotX1', 'dotX2', 'x1', 'x2', 'startX', 'endX', 'x', 'cx'):
                if v.get(k) is not None:
                    xs.append(v[k])
            for k in ('dotY1', 'dotY2', 'y1', 'y2', 'startY', 'endY', 'y', 'cy'):
                if v.get(k) is not None:
                    ys.append(v[k])
        print('SYMBOL', title, dict(ts), 'x', (min(xs), max(xs)) if xs else None, 'y', (min(ys), max(ys)) if ys else None)
    elif h.get('docType') == 'SCH_PAGE':
        meta = d['recs'].get(('META', 'META'), (0, {}))[1]
        print('SCH_PAGE', meta.get('title'), 'recs', len(d['recs']))
