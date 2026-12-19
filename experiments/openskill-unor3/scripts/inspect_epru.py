import json, sys, collections

def parse(path):
    docs = []
    cur = None
    for line in open(path, encoding='utf-8'):
        line = line.strip()
        if not line or '||' not in line:
            continue
        o_s, i_s = line.split('||', 1)
        if i_s.endswith('|'):
            i_s = i_s[:-1]
        o = json.loads(o_s)
        i = json.loads(i_s) if i_s else ''
        if o.get('type') == 'DOCHEAD':
            cur = {'head': i, 'recs': []}
            docs.append(cur)
        elif cur is not None:
            cur['recs'].append((o, i))
    return docs

if __name__ == '__main__':
    path = sys.argv[1]
    mode = sys.argv[2] if len(sys.argv) > 2 else 'all'
    docs = parse(path)
    for d in docs:
        dt = d['head'].get('docType')
        if dt == 'SYMBOL' and mode in ('all', 'sym'):
            print('=== SYMBOL', d['head']['uuid'])
            for o, i in d['recs']:
                t = o.get('type')
                if t == 'META':
                    print('  META', {k: i.get(k) for k in ('title', 'docType', 'description', 'version') if k in i})
                elif t == 'PIN':
                    print('  PIN', o.get('id'), i)
                elif t == 'PART':
                    print('  PART', o.get('id'), json.dumps(i)[:200])
        if dt == 'SCH_PAGE' and mode in ('all', 'page'):
            print('=== SCH_PAGE')
            for o, i in d['recs']:
                t = o.get('type')
                if t in ('RECT', 'TEXT', 'WIRE', 'LINE', 'CANVAS'):
                    print(' ', t, o.get('id'), json.dumps(i, ensure_ascii=False)[:480])
                elif t == 'COMPONENT':
                    print('  COMPONENT', o.get('id'), {k: i.get(k) for k in ('x', 'y', 'rotation', 'isMirror', 'partId')})
                elif t == 'ATTR':
                    pid = i.get('parentId')
                    key = i.get('key')
                    if key in ('Symbol', 'Designator', 'Name', 'Value', 'FootPrint', 'Footprint', 'Device', 'Global Net Name', 'Supplier Part', 'Manufacturer Part', 'LCSC Part Name', 'DeviceName'):
                        print('    ATTR', o.get('id'), pid, key, {k: i.get(k) for k in ('x', 'y', 'rotation', 'valueVisible', 'keyVisible', 'align', 'fontSize', 'value') if k in i})
