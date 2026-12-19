import zipfile, io, json, sys, collections, os

ep = sys.argv[1]
outdir = sys.argv[2]
z = zipfile.ZipFile(ep)
inner_name = [n for n in z.namelist() if n.endswith('.epru')][0]
inner = z.read(inner_name)
os.makedirs(outdir, exist_ok=True)
open(os.path.join(outdir, '1_UNO_R3.esch2'), 'wb').write(inner)

# count per docType and per record type on the main page
docs = []
cur = None
txt = inner.decode('utf-8')
for line in txt.splitlines():
    line = line.strip()
    if '||' not in line:
        continue
    o, i = line.split('||', 1)
    if i.endswith('|'):
        i = i[:-1]
    try:
        o = json.loads(o)
    except Exception:
        continue
    if o.get('type') == 'DOCHEAD':
        try:
            h = json.loads(i)
        except Exception:
            continue
        cur = {'head': h, 'recs': {}}
        docs.append(cur)
    elif cur is not None:
        k = (o.get('type'), o.get('id', o.get('type')))
        tk = o.get('ticket', 0)
        if k not in cur['recs'] or tk >= cur['recs'][k][0]:
            cur['recs'][k] = tk
print('docTypes', dict(collections.Counter(d['head'].get('docType') for d in docs)))
for d in docs:
    if d['head'].get('docType') == 'SCH_PAGE':
        c = collections.Counter(t for t, rid in d['recs'].keys())
        print('page uuid', d['head'].get('uuid'), 'updateTime', d['head'].get('updateTime'), dict(c))
