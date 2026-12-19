import re, json, sys
t = open('export/b02_netlist_protel2.txt', encoding='utf-8', errors='replace').read()
blocks = re.findall(r'\(\n(.*?)\n\)', t, re.S)
nets = []
for b in blocks:
    lines = [l for l in b.split('\n') if l.strip()]
    if not lines:
        continue
    name = lines[0].strip()
    pins = [re.split(r'\s+', l.strip())[0] for l in lines[1:]]
    nets.append((name, pins))
print('nets', len(nets))
for n, p in nets:
    print('  %-10s %2d  %s' % (n, len(p), ' '.join(p)))
j = json.load(open('export/b02_netlist_jlceda.json', encoding='utf-8'))
c = j.get('components')
print('jl components type', type(c).__name__, 'len', len(c))
if isinstance(c, dict):
    k0 = list(c.keys())[:3]
    print('jl sample keys', k0)
    print('jl sample val', json.dumps(c[k0[0]], ensure_ascii=False)[:300])
