# -*- coding: utf-8 -*-
"""由 uno_route_validate.py 生成 v6 校验器：虚拟几何 + text_rects 障碍检查"""
ROOT = 'D:/666Workplace/LCEDA-Pro/'
s = open(ROOT + 'scripts/build/uno_route_validate.py', encoding='utf-8').read()
s = s.replace('uno-route-plan-v1.json', 'uno-route-plan-v6.json')
s = s.replace("GEOM = json.load(open(ROOT + 'design/uno-mp-geom-now.json', encoding='utf-8'))['value']['pages']",
              "GEOM = json.load(open(ROOT + 'design/uno-mp-geom-v6-virtual.json', encoding='utf-8'))['pages']")
old = """                b = GEO[ref_key[ref]]['bbox']
                bx0, bx1 = c['x'] + b['minX'], c['x'] + b['maxX']
                by0, by1 = c['y'] + b['minY'], c['y'] + b['maxY']"""
new = """                b = c.get('bbox') or GEO[ref_key[ref]]['bbox']
                if isinstance(b, dict):
                    bx0, bx1 = c['x'] + b['minX'], c['x'] + b['maxX']
                    by0, by1 = c['y'] + b['minY'], c['y'] + b['maxY']
                else:
                    bx0, bx1 = c['x'] + b[0], c['x'] + b[2]
                    by0, by1 = c['y'] + b[1], c['y'] + b[3]"""
assert old in s
s = s.replace(old, new)
# add text_rects check right after the body-hit loop inside section 5
anchor = """                else:
                    if bx0 < x1 < bx1 and max(min(y1, y2), by0) < min(max(y1, y2), by1):
                        issues.append('%s c%d route %s hits body %s' % (tag, cl['cluster'], s['net'], ref))
"""
assert anchor in s
add = anchor + """                for tr in c.get('text_rects', []):
                    tx0, ty0, tx1, ty1 = tr
                    if y1 == y2:
                        if ty0 < y1 < ty1 and max(min(x1, x2), tx0) < min(max(x1, x2), tx1):
                            issues.append('%s c%d route %s hits text %s %s' % (tag, cl['cluster'], s['net'], ref, tr))
                    else:
                        if tx0 < x1 < tx1 and max(min(y1, y2), ty0) < min(max(y1, y2), ty1):
                            issues.append('%s c%d route %s hits text %s %s' % (tag, cl['cluster'], s['net'], ref, tr))
"""
s = s.replace(anchor, add)
open(ROOT + 'scripts/build/uno_route_validate_v6.py', 'w', encoding='utf-8').write(s)
print('written')
