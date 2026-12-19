#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Invoke lceda-pro with a JS code file and optional JSON args, saving the raw envelope.

ESP32-C3 minimal-board helper; it does not modify the project itself.
    python scripts/build/esp32c3_invoke.py --js scripts/audit/snapshot.js \
        --args-json '{"pageUuid":"...","projectId":"..."}' --out design/esp32c3-minimal/evidence/base.json
"""
import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--js', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--session', required=True)
    ap.add_argument('--timeout', type=int, default=300000)
    ap.add_argument('--args-json')
    ap.add_argument('--args-file')
    a = ap.parse_args()
    js = Path(a.js)
    if not js.is_absolute():
        js = ROOT / js
    out = Path(a.out)
    if not out.is_absolute():
        out = ROOT / out
    out.parent.mkdir(parents=True, exist_ok=True)
    exe = shutil.which('lceda-pro') or 'D:/Applications/IDEs/lceda-pro/lceda-pro.exe'
    cmd = [exe, 'invoke', '--session', a.session, '--timeout', str(a.timeout), '--code-file', str(js)]
    if a.args_file:
        args_path = Path(a.args_file)
        if not args_path.is_absolute():
            args_path = ROOT / args_path
        args_text = args_path.read_text(encoding='utf-8-sig')
    else:
        args_text = a.args_json
    if args_text:
        # Fail early on shells that strip embedded double quotes from --args-json.
        args_doc = json.loads(args_text)
        cmd += ['--args', json.dumps(args_doc, ensure_ascii=True, separators=(',', ':'))]
    r = subprocess.run(cmd, capture_output=True, timeout=a.timeout / 1000.0 + 45)
    stdout = r.stdout.decode('utf-8', 'replace')
    stderr = r.stderr.decode('utf-8', 'replace')
    pos = stdout.find('{')
    if pos < 0:
        print(f'NO_JSON rc={r.returncode} stdout={stdout[:500]} stderr={stderr[:500]}', file=sys.stderr)
        return 1
    raw = stdout[pos:]
    try:
        doc = json.loads(raw)
    except json.JSONDecodeError as e:
        print(f'BAD_JSON {e}: {raw[:500]} stderr={stderr[:300]}', file=sys.stderr)
        return 1
    out.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding='utf-8')
    ok = doc.get('ok') is True
    val = doc.get('value')
    summary = {
        'ok': ok,
        'out': str(out),
        'valueKeys': sorted(val.keys()) if isinstance(val, dict) else None,
    }
    if isinstance(val, dict):
        for k in ('ok', 'mode', 'saved', 'errors', 'aborted', 'numErrors', 'numWarnings'):
            if k in val:
                summary[k] = val[k] if not isinstance(val[k], list) else len(val[k])
        if 'doc' in val:
            summary['doc'] = val['doc']
        if 'netMap' in val:
            summary['netMap'] = {'nets': len(val['netMap']), 'pins': sum(len(v) for v in val['netMap'].values())}
        if 'drc' in val:
            summary['drc'] = val['drc'].get('total') if isinstance(val['drc'], dict) else val['drc']
    print(json.dumps(summary, ensure_ascii=False))
    return 0 if ok else 2


if __name__ == '__main__':
    raise SystemExit(main())
