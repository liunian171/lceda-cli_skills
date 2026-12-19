import json, sys

for p in sys.argv[1:]:
    d = json.load(open(p, encoding='utf-8'))
    v = d.get('value', d) if isinstance(d, dict) else d
    if isinstance(v, dict):
        for k, lst in v.items():
            print('###', p, k, len(lst) if isinstance(lst, list) else type(lst))
            if isinstance(lst, list):
                for it in lst[:14]:
                    if isinstance(it, dict):
                        print('   ', it.get('lcsc'), '|', it.get('name'), '|', it.get('mfr'), '|', it.get('fp'), '|', it.get('sym'), '|', it.get('symUuid'))
                    else:
                        print('   ', str(it)[:150])
            else:
                print('   ', str(lst)[:300])
    elif isinstance(v, list):
        for it in v:
            print('  ', json.dumps(it, ensure_ascii=False)[:300])
