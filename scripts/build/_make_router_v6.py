# -*- coding: utf-8 -*-
"""由 uno_route_layout.py 生成 v6 版路由器：仅改输入/输出路径与障碍模型（bbox + text_rects 用虚拟几何）"""
import re
ROOT = 'D:/666Workplace/LCEDA-Pro/'
s = open(ROOT + 'scripts/build/uno_route_layout.py', encoding='utf-8').read()
s = s.replace("uno-mp-geom-now.json", "uno-mp-geom-v6-virtual.json")
s = s.replace("uno-route-plan-v1.json", "uno-route-plan-v6.json")
s = s.replace("'version': 'route-v1'", "'version': 'route-v6'")
old = """            b = GEO[ref_key[ref]]['bbox']
            x0 = c['x'] + b['minX']; x1 = c['x'] + b['maxX']
            y0 = c['y'] + b['minY']; y1 = c['y'] + b['maxY']"""
new = """            b = c.get('bbox') or GEO[ref_key[ref]]['bbox']
            x0 = c['x'] + b[0]; x1 = c['x'] + b[2]
            y0 = c['y'] + b[1]; y1 = c['y'] + b[3]"""
assert old in s
s = s.replace(old, new)
pat = re.compile(r"self\._block_rect\(x0 - 6, y1 \+ 2, x1 \+ 6, y1 \+ 16\)\s*\n\s*self\._block_rect\(x0 - 6, y0 - 16, x1 \+ 6, y0 - 2\)")
assert pat.search(s)
s = pat.sub("for tr in c.get('text_rects', []):\n                self._block_rect(tr[0], tr[1], tr[2], tr[3])", s)
open(ROOT + 'scripts/build/uno_route_layout_v6.py', 'w', encoding='utf-8').write(s)
print('written uno_route_layout_v6.py', len(s))
