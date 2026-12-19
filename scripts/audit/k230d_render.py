# -*- coding: utf-8 -*-
"""k230d_render.py —— 只读：用 sch_Document.renderRegion 渲染 K230D 工程各页到 PNG。
用法:
  python scripts/audit/k230d_render.py --all --width 1800 --outdir design/k230d/shots
  python scripts/audit/k230d_render.py --tag P02 --width 2400 --out design/k230d/shots/p02_big.png [--region 0 0 1170 825]
说明：renderRegion 不画图框/标题栏（那部分用 getSchematicPageInfo 的 titleBlockData 证据）。
"""
import argparse, base64, json, os, subprocess, sys

ROOT = 'D:/666Workplace/LCEDA-Pro/'
EXE = 'D:/Applications/IDEs/lceda-pro/lceda-pro.exe'
PID = 'c037499e554647fba12a601efb40204b'
SCH = '主板原理图'
SID = '70fd9791-e76d-48e5-956e-b67f781cb662'
PAGES = [
    ('P01', 'Power Architecture Block'), ('P02', 'Power SUPPLY USB AND PIN'), ('P03', 'Power SUPPLY 8-24V'),
    ('P04', 'Power-0V8-1V1-1V8-3V3'), ('P05', 'K230D BOOT'), ('P06', 'K230D GPIO'),
    ('P07', 'K230D GPIO PINOUT'), ('P08', 'K230D POWER'), ('P09', 'INT_LPDDR4'), ('P10', 'CSI INTERFACE'),
    ('P11', 'DSI INTERFACE AND TP'), ('P12', 'WIFI'), ('P13', 'DBG AUDIO KEY LED'), ('P14', 'TF CARD OR SDNAND'),
    ('P15', 'FAN AND BEEP'), ('P16', 'Screw Holes'),
]


def render(session, page, region, width, out, timeout=120000):
    js = (
        "const A = " + json.dumps({'projectId': PID, 'schematicName': SCH, 'pageName': page, 'region': region, 'width': width, 'format': 'png'}, ensure_ascii=False) + ";\n"
        "const toB64 = (f) => new Promise((res, rej) => { const r = new FileReader(); r.onload = () => res(String(r.result).split(',')[1] || ''); r.onerror = rej; r.readAsDataURL(f); });\n"
        "const res = await eda.sch_Document.renderRegion({ projectId: A.projectId, schematicName: A.schematicName, pageName: A.pageName, region: A.region, width: A.width, format: 'png' });\n"
        "const file = res && res.value instanceof Blob ? res.value : res;\n"
        "if (!(file instanceof Blob)) throw new Error('RENDER_NOT_BLOB');\n"
        "return { size: file.size, b64: await toB64(file) };\n"
    )
    tmp = os.path.join(ROOT, 'design', '_tmp_k230d_render_%d.js' % os.getpid())
    open(tmp, 'w', encoding='utf-8').write(js)
    try:
        r = subprocess.run([EXE, 'invoke', '--session', session, '--timeout', str(timeout), '--code-file', tmp],
                           capture_output=True, timeout=timeout + 30)
        out_s = r.stdout.decode('utf-8', 'ignore')
        i = out_s.find('{')
        if i < 0:
            print('FAIL nojson', page, out_s[:300], r.stderr.decode('utf-8', 'ignore')[:300]); return False
        d = json.loads(out_s[i:])
        if not d.get('ok'):
            print('FAIL', page, json.dumps(d, ensure_ascii=False)[:400]); return False
        b64 = d['value']['b64']
        os.makedirs(os.path.dirname(out), exist_ok=True)
        open(out, 'wb').write(base64.b64decode(b64))
        print('WROTE', out, 'bytes', d['value']['size'])
        return True
    finally:
        try: os.remove(tmp)
        except OSError: pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--session', default=SID)
    ap.add_argument('--all', action='store_true')
    ap.add_argument('--tag')
    ap.add_argument('--width', type=int, default=1800)
    ap.add_argument('--region', nargs=4, type=float, default=[0, 0, 1170, 825])
    ap.add_argument('--outdir', default='design/k230d/shots')
    ap.add_argument('--out')
    a = ap.parse_args()
    region = {'minX': a.region[0], 'minY': a.region[1], 'maxX': a.region[2], 'maxY': a.region[3]}
    if a.all:
        for tag, name in PAGES:
            render(a.session, name, region, a.width, os.path.join(ROOT, a.outdir, tag.lower() + '.png'))
    else:
        name = dict(PAGES)[a.tag]
        out = a.out or os.path.join(ROOT, a.outdir, a.tag.lower() + '.png')
        ok = render(a.session, name, region, a.width, out)
        sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
