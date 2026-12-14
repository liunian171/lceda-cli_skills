#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
scan-overlap.py —— 对 scan-overlap.sh 的分块图逐块判重叠，按严重度排序

用法: python scripts/audit/scan-overlap.py design/bc-blocks
"""
import os
import sys
import subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def main():
    d = sys.argv[1]
    grid = {}
    for line in open(os.path.join(d, 'grid.txt'), encoding='utf-8'):
        tag, a, b, c, e = line.split()
        grid[tag] = tuple(float(x) for x in (a, b, c, e))

    rows = []
    for tag, reg in sorted(grid.items()):
        png = os.path.join(d, 'b_%s.png' % tag)
        if not os.path.exists(png):
            continue
        out = subprocess.run([sys.executable, os.path.join(ROOT, 'design', 'analyze-overlap.py'),
                              png, '--dilate', '2'], capture_output=True, text=True).stdout.strip()
        import json
        try:
            j = json.loads(out.splitlines()[-1])
        except Exception:
            print('  %s parse-fail' % tag)
            continue
        touch = j.get('touchPixels') or {}
        tot = sum(touch.values())
        rows.append((tot, tag, reg, j.get('verdict'), touch, j.get('sides')))

    rows.sort(reverse=True)
    print('%-8s %-28s %-9s %-46s %s' % ('block', 'region', 'verdict', 'touchPixels', 'sides'))
    for tot, tag, reg, verdict, touch, sides in rows:
        print('%-8s (%6.1f,%6.1f)-(%6.1f,%6.1f) %-9s %-46s %s'
              % (tag, reg[0], reg[1], reg[2], reg[3], verdict, touch, sides))


if __name__ == '__main__':
    main()
