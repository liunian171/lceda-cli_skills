# -*- coding: utf-8 -*-
"""通过 lceda-pro invoke 执行 JS 文件并把返回 JSON 存盘（避免 PowerShell 直调丢失 stdout）。
用法: python scripts/audit/run_invoke.py --js scripts/build/uno-v6-apply-p1.js --out design/apply-v6-p1.json [--session SID] [--timeout 240000]
"""
import argparse, json, subprocess, sys

ROOT = 'D:/666Workplace/LCEDA-Pro/'
EXE = 'D:/Applications/IDEs/lceda-pro/lceda-pro.exe'
SID = '77d9d02c-0b45-47fe-bb75-ee6bc9796a93'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--js', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--session', default=SID)
    ap.add_argument('--timeout', type=int, default=240000)
    ap.add_argument('--quiet', action='store_true')
    a = ap.parse_args()
    js = a.js if ':' in a.js else ROOT + a.js
    r = subprocess.run([EXE, 'invoke', '--session', a.session, '--timeout', str(a.timeout), '--code-file', js],
                       capture_output=True, timeout=a.timeout / 1000.0 + 40)
    out = r.stdout.decode('utf-8', 'replace')
    err = r.stderr.decode('utf-8', 'replace')
    i = out.find('{')
    if i < 0:
        print('NO_JSON stdout=', out[:500], 'stderr=', err[:500], 'rc=', r.returncode)
        sys.exit(1)
    d = json.loads(out[i:])
    if a.out.endswith('.json'):
        json.dump(d, open(ROOT + a.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    else:
        open(ROOT + a.out, 'w', encoding='utf-8').write(out[i:])
    v = d.get('value', d)
    if not a.quiet:
        if isinstance(v, dict):
            keys = [k for k in v if k not in ('b64',)]
            slim = {k: v[k] for k in keys}
            print(json.dumps({'ok': d.get('ok'), 'value': slim}, ensure_ascii=False)[:3000])
        else:
            print(json.dumps(d, ensure_ascii=False)[:2000])


if __name__ == '__main__':
    main()
