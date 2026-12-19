import json, sys, glob, os

def brief(item):
    if not isinstance(item, dict):
        return str(item)[:120]
    keys = ['name', 'uuid', 'supplierId', 'manufacturer', 'footprintName', 'symbolUuid', 'libraryUuid', 'description', 'lcscPartName', 'productName', 'value', 'status']
    return {k: item.get(k) for k in keys if k in item}

if __name__ == '__main__':
    pats = sys.argv[1:]
    for p in sorted(glob.glob('export/_s*.json') + glob.glob('export/_geom*.json')):
        try:
            d = json.load(open(p, encoding='utf-8'))
        except Exception as e:
            print(p, 'ERR', e); continue
        v = d.get('value', d) if isinstance(d, dict) else d
        txt = json.dumps(v, ensure_ascii=False)
        for pat in pats:
            if pat.lower() in txt.lower():
                print('==', p, 'pattern', pat)
                # walk items
                def walk(x):
                    if isinstance(x, list):
                        for y in x: walk(y)
                    elif isinstance(x, dict):
                        nm = str(x.get('name', '')) + ' ' + str(x.get('supplierId', '')) + ' ' + str(x.get('manufacturerPart', '')) + ' ' + str(x.get('description', ''))
                        if pat.lower() in nm.lower():
                            print('  ', json.dumps(brief(x), ensure_ascii=False)[:300])
                        for kk in ('items', 'results', 'list'):
                            if kk in x: walk(x[kk])
                walk(v)
