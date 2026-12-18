# -*- coding: utf-8 -*-
"""render_page.py —— 用 sch_Document.renderRegion 渲染指定图页区域并落盘 PNG。
用法: python scripts/audit/render_page.py --page "电源与复位指示" --region 0 0 1170 825 --width 1400 --out design/shots/x.png [--session SID]
说明：PowerShell 对 --args JSON 的引号不友好，这里直接把参数写进临时 JS（--code-file）。
"""
import argparse, base64, json, os, subprocess, sys, tempfile

ROOT = 'D:/666Workplace/LCEDA-Pro/'
EXE = 'D:/Applications/IDEs/lceda-pro/lceda-pro.exe'
PID = '50890104b60a4ad58b9ec7504028c606'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--session', default='77d9d02c-0b45-47fe-bb75-ee6bc9796a93')
    ap.add_argument('--page', required=True)
    ap.add_argument('--region', nargs=4, type=float, required=True)
    ap.add_argument('--width', type=int, default=1400)
    ap.add_argument('--out', required=True)
    ap.add_argument('--timeout', type=int, default=120000)
    a = ap.parse_args()
    region = {'minX': a.region[0], 'minY': a.region[1], 'maxX': a.region[2], 'maxY': a.region[3]}
    js = (
        "const A = " + json.dumps({'projectId': PID, 'schematicName': 'Schematic1', 'pageName': a.page,
                                   'region': region, 'width': a.width, 'format': 'png'}, ensure_ascii=False) + ";\n"
        "const toB64 = (f) => new Promise((res, rej) => { const r = new FileReader(); r.onload = () => res(String(r.result).split(',')[1] || ''); r.onerror = rej; r.readAsDataURL(f); });\n"
        "const res = await eda.sch_Document.renderRegion({ projectId: A.projectId, schematicName: A.schematicName, pageName: A.pageName, region: A.region, width: A.width, format: 'png' });\n"
        "const file = res && res.value instanceof Blob ? res.value : res;\n"
        "if (!(file instanceof Blob)) throw new Error('RENDER_NOT_BLOB');\n"
        "return { size: file.size, b64: await toB64(file) };\n"
    )
    tmp = os.path.join(ROOT, 'design', '_tmp_render_%d.js' % os.getpid())
    open(tmp, 'w', encoding='utf-8').write(js)
    try:
        r = subprocess.run([EXE, 'invoke', '--session', a.session, '--timeout', str(a.timeout), '--code-file', tmp],
                           capture_output=True, timeout=a.timeout / 1000.0 + 30)
        out = r.stdout.decode('utf-8', 'ignore')
        i = out.find('{')
        d = json.loads(out[i:])
        if not d.get('ok'):
            print('FAIL', json.dumps(d, ensure_ascii=False)[:500]); sys.exit(1)
        b64 = d['value']['b64']
        open(a.out, 'wb').write(base64.b64decode(b64))
        print('WROTE', a.out, 'bytes', d['value']['size'])
    finally:
        try: os.remove(tmp)
        except OSError: pass


if __name__ == '__main__':
    main()
