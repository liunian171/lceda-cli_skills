import json, sys

path = sys.argv[1]
s = open(path, encoding='utf-8').read()
i = s.find('{'); d = 0
for j, c in enumerate(s[i:], i):
    d += (c == '{') - (c == '}')
    if d == 0:
        e = j + 1
        break
o = json.loads(s[i:e])['value']
print('comps', o['comps'], 'wires', o['wires'], 'texts', o['texts'],
      'nets', o['nets'], 'pinCount', o['pinCount'], 'drc', o['drcCount'])
print('DES:', ' '.join(o['des']))
if o['drcItems']:
    print('DRC items:', o['drcItems'])
print('--- nets ---')
for k in sorted(o['netMap']):
    print('  %-8s = %s' % (k, ','.join(o['netMap'][k])))
