#!/usr/bin/env python
"""analyze-overlap.py —— 用渲染像素判断「文字是否压住符号 / 导线 / 引脚名」

为什么要像素法：
  CLI 没有文本包围盒接口（无 bbox / 无字符宽度测量）。文字实际占位只有画布知道，
  我们能拿到的只有「锚点 + FontSize + AlignMode + Rotation」。
  → 用 sch_Document.renderRegion 出图，按固定配色分离图层，直接量接触。

实测配色（深色主题，误差 ±8）：
  (0,0,255)   网络标签文字        ← text
  (0,0,128)   网络标签文字（暗态/被压）
  (160,0,0)   器件符号线框 / 引脚 ← sym
  (136,0,0)   引脚名 / 引脚号文字 ← sym
  (0,136,0)   导线                ← wire
  (0,255,0)   LED 等图形填充      ← fill
  (153,153,153) 引脚端点灰点      ← pin
  (0,0,0)     背景

用法：
  python design/analyze-overlap.py <png> [--dilate N]
输出：各类接触像素数、侵入比、接触位置（左/右/上/下）、判据 OVERLAP / CLEAR
"""
import sys, json, struct, zlib

PALETTE = [
    ('text', (0, 0, 255)), ('text', (0, 0, 128)),
    ('sym', (160, 0, 0)), ('sym', (136, 0, 0)), ('sym', (135, 0, 0)),
    ('wire', (0, 136, 0)), ('wire', (0, 135, 0)), ('wire', (0, 137, 0)),
    ('fill', (0, 255, 0)),
    ('pin', (153, 153, 153)),
]

def load_png(path):
    data = open(path, 'rb').read()
    assert data[:8] == b'\x89PNG\r\n\x1a\n', 'not png'
    pos, idat, w, h, bd, ct = 8, b'', 0, 0, 8, 6
    while pos < len(data):
        ln = struct.unpack('>I', data[pos:pos+4])[0]
        typ = data[pos+4:pos+8]
        chunk = data[pos+8:pos+8+ln]
        if typ == b'IHDR':
            w, h, bd, ct = struct.unpack('>IIBB', chunk[:10])
        elif typ == b'IDAT':
            idat += chunk
        elif typ == b'IEND':
            break
        pos += 12 + ln
    assert bd == 8 and ct in (2, 6), f'unsupported bd={bd} ct={ct}'
    nch = 3 if ct == 2 else 4
    raw = zlib.decompress(idat)
    stride = w * nch
    out, prev, p = [], bytearray(stride), 0
    for _ in range(h):
        f = raw[p]; p += 1
        line = bytearray(raw[p:p+stride]); p += stride
        if f == 1:
            for i in range(nch, stride): line[i] = (line[i] + line[i-nch]) & 255
        elif f == 2:
            for i in range(stride): line[i] = (line[i] + prev[i]) & 255
        elif f == 3:
            for i in range(stride):
                a = line[i-nch] if i >= nch else 0
                line[i] = (line[i] + ((a + prev[i]) >> 1)) & 255
        elif f == 4:
            for i in range(stride):
                a = line[i-nch] if i >= nch else 0
                b = prev[i]; c = prev[i-nch] if i >= nch else 0
                pa, pb, pc = abs(b-c), abs(a-c), abs(a+b-2*c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                line[i] = (line[i] + pr) & 255
        out.append(line); prev = line
    return w, h, nch, out

def classify(px, tol=8):
    r, g, b = px[0], px[1], px[2]
    for name, (cr, cg, cb) in PALETTE:
        if abs(r-cr) <= tol and abs(g-cg) <= tol and abs(b-cb) <= tol:
            return name
    return 'bg'

def main():
    png = sys.argv[1]
    dilate = int(sys.argv[sys.argv.index('--dilate')+1]) if '--dilate' in sys.argv else 2
    w, h, nch, rows = load_png(png)
    cls = [[classify(rows[y][x*nch:x*nch+3]) for x in range(w)] for y in range(h)]

    counts = {}
    text = []
    for y in range(h):
        for x in range(w):
            c = cls[y][x]
            counts[c] = counts.get(c, 0) + 1
            if c == 'text':
                text.append((x, y))
    if not text:
        print(json.dumps({'file': png, 'verdict': 'NO_TEXT', 'counts': counts}, ensure_ascii=False)); return

    xs = [p[0] for p in text]; ys = [p[1] for p in text]
    bx = [min(xs), min(ys), max(xs), max(ys)]
    cx, cy = (bx[0]+bx[2])/2, (bx[1]+bx[3])/2

    touch = {}
    sides = {'left': 0, 'right': 0, 'up': 0, 'down': 0}
    hit_pts = []
    for (x, y) in text:
        for dy in range(-dilate, dilate+1):
            for dx in range(-dilate, dilate+1):
                nx, ny = x+dx, y+dy
                if 0 <= nx < w and 0 <= ny < h:
                    c = cls[ny][nx]
                    if c in ('sym', 'wire', 'fill', 'pin'):
                        touch[c] = touch.get(c, 0) + 1
                        hit_pts.append((nx, ny))
                        if nx < cx: sides['left'] += 1
                        elif nx > cx: sides['right'] += 1
                        if ny < cy: sides['up'] += 1
                        else: sides['down'] += 1
                        break

    px = len(text)
    worst = max(touch.values()) if touch else 0
    res = {
        'file': png, 'size': [w, h], 'dilate': dilate,
        'counts': counts,
        'textPixels': px,
        'textBBox': bx,
        'touchPixels': touch,
        'intrusionRatio': round(sum(touch.values()) / px, 3) if touch else 0.0,
        'sides': sides,
        'verdict': 'OVERLAP' if worst >= max(6, px*0.005) else ('EDGE' if touch else 'CLEAR'),
    }
    print(json.dumps(res, ensure_ascii=False))

if __name__ == '__main__':
    main()
