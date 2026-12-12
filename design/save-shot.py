import json, base64, sys, re

# 从 invoke 的 stdout 里取出首个完整 JSON 对象，把其中的 b64 落成 PNG
raw = open(sys.argv[1], 'r', encoding='utf-8', errors='ignore').read()
i = raw.find('{')
obj, _ = json.JSONDecoder().raw_decode(raw[i:])
val = obj.get('value') or {}
b64 = val.get('b64') or ''
if not b64:
    print('NO_B64', json.dumps(obj, ensure_ascii=False)[:400]); sys.exit(1)
out = sys.argv[2]
open(out, 'wb').write(base64.b64decode(b64))
print('WROTE', out, len(b64), 'b64')
print('project:', val.get('project'), 'blobSize:', val.get('blobSize'), 'zoomErr:', val.get('zoomErr'))
