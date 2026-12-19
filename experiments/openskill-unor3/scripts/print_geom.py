import json, sys

path = sys.argv[1]
d = json.load(open(path, encoding='utf-8'))['value']
for k, v in d.items():
    if 'err' in v:
        print('==', k, 'ERR', v['err'], v.get('candidates'))
        continue
    print('==', k, '|', v['name'], '|', v['lcsc'], '|', v['fp'], '| body', v['body'], '| full', v['full'])
    for p in (v['pins'] or []):
        print('    pin', p)
