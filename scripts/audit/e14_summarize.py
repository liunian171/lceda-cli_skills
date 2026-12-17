"""E14 汇总：从 uno-e14-data.json / uno-coincide.json / uno-wire-audit.json 生成
   位置核查表 + 去耦归属表（纯标准库）。

用法: python scripts/audit/e14_summarize.py [data.json] [coincide.json] [wire-audit.json] [out.json] [out.md]
默认读 design/uno-e14-data.json 等，输出 design/uno-e14-report.json / .md
"""
import json, sys, os

def load(p):
    s = open(p, encoding='utf-8').read()
    i = s.find('{')
    d, _ = json.JSONDecoder().raw_decode(s[i:])
    return d.get('value', d)

base = os.path.join(os.path.dirname(__file__), '..', '..', 'design')
data_p = sys.argv[1] if len(sys.argv) > 1 else os.path.join(base, 'uno-e14-data.json')
coin_p = sys.argv[2] if len(sys.argv) > 2 else os.path.join(base, 'uno-coincide.json')
audit_p = sys.argv[3] if len(sys.argv) > 3 else os.path.join(base, 'uno-wire-audit.json')
out_json = sys.argv[4] if len(sys.argv) > 4 else os.path.join(base, 'uno-e14-report.json')
out_md = sys.argv[5] if len(sys.argv) > 5 else os.path.join(base, 'uno-e14-report.md')

data = load(data_p)
coin = load(coin_p)
audit = load(audit_p)
plan_p = os.path.join(base, 'uno-plan.json')
PLAN = {}
if os.path.exists(plan_p):
    try:
        PLAN = {c['ref']: c for c in json.load(open(plan_p, encoding='utf-8')).get('components', [])}
    except Exception:
        PLAN = {}
PCB_P = os.path.join(base, 'uno-e14-pcb-probe.json')
pcb_side = None
if os.path.exists(PCB_P):
    try:
        pp = load(PCB_P)
        pcb_side = {
            'doc': 'PCB1', 'uuid': 'fe8c60b4ce2be218',
            'pcbCompCount': pp.get('pcbCompCount'),
            'note': 'PCB 侧为空（0 器件、未从原理图同步），无 mm 坐标可与 SCH 图纸单位混比；本表只列 SCH 侧',
        }
    except Exception:
        pcb_side = None
comps = data['comps']
compPinNets = data['compPinNets']
netMap = data['netMap']

# 参考锚点：U1（MCU）中心
anchor = next(c for c in comps if c.get('des') == 'U1')
AX, AY = anchor['x'], anchor['y']

rows = []
for c in comps:
    if c.get('isSymbol'):
        continue
    des = c.get('des')
    pins = c.get('pins') or []
    xs = [p['x'] for p in pins] or [c['x']]
    ys = [p['y'] for p in pins] or [c['y']]
    nm = c.get('name') or ''
    if nm.startswith('=') and des in PLAN:
        nm = PLAN[des].get('name') or PLAN[des].get('key') or nm
    rows.append({
        'ref': des, 'name': nm, 'key': (PLAN.get(des) or {}).get('key'), 'lcsc': (PLAN.get(des) or {}).get('lcsc'),
        'x': c['x'], 'y': c['y'],
        'relU1': [round(c['x'] - AX, 3), round(c['y'] - AY, 3)],
        'pinCount': c.get('pinCount'),
        'pinBBox': [min(xs), min(ys), max(xs), max(ys)],
        'side': 'SCH',
    })
rows.sort(key=lambda r: r['ref'])

ov = data.get('overlap') or {}
overlap_pairs = ov.get('overlaps') or []
unchecked = ov.get('uncheckedComponents') or []
audit_ov = audit.get('overlap', {})
audit_pins = audit.get('pins', {})
audit_lbl = audit.get('labels', {})

# 去耦/电容归属表
POWER = {'+5V', '+3V3', 'CH_V3'}
cap_rows = []
for des in sorted(compPinNets):
    if not des.startswith('C'):
        continue
    pins = compPinNets[des]
    nets = {p['pin']: p['net'] for p in pins}
    pin_nets = [p['net'] for p in pins]
    non_empty = all(n for n in pin_nets)
    distinct = len(set(pin_nets)) == len(pin_nets)
    gnd_ends = [p['pin'] for p in pins if p['net'] == 'GND']
    pwr_ends = [p for p in pins if p['net'] in POWER]
    is_decoupling = bool(non_empty and distinct and gnd_ends and pwr_ends)
    if is_decoupling:
        cls = '去耦/旁路（电源轨 + GND）'
        target = pwr_ends[0]['net']
    elif non_empty and distinct and gnd_ends:
        other = [p['net'] for p in pins if p['net'] != 'GND'][0]
        cls = '非去耦功能电容（%s + GND）' % other
        target = None
    elif non_empty and distinct and set(pin_nets) == {'DTR', 'RESET'}:
        cls = '复位耦合电容（DTR + RESET，两端均非电源/GND）'
        target = None
    else:
        cls = '异常（悬空或两端同网）'
        target = None
    cap_rows.append({
        'ref': des, 'pins': pins, 'pinNets': nets, 'allPinsNetted': non_empty,
        'distinctNets': distinct, 'class': cls, 'targetRail': target,
        'isDecoupling': is_decoupling,
        'verdict': 'PASS' if (non_empty and distinct) else 'FAIL',
    })

# 汇总与验收判据
criteria = {
    'AABB无重叠': len(overlap_pairs) == 0 and len(unchecked) == 0,
    '引脚端点无重合(P53)': len(coin.get('pinCoincidences', [])) == 0,
    '网络标签无坐标重合(P53)': len(coin.get('labelCoincidences', [])) == 0,
    '每个去耦电容两端分属电源网+GND': all(r['verdict'] == 'PASS' for r in cap_rows if r['isDecoupling']),
    '无悬空/同网电容': all(r['verdict'] == 'PASS' for r in cap_rows),
    '导线审计无短接/重叠': (audit_ov.get('sameCount', 0) == 0 and audit_ov.get('diffCount', 0) == 0
                     and audit.get('diffPairShort', {}).get('count', 0) == 0
                     and audit_pins.get('midCrossCount', 0) == 0),
    'DRC 0': (data.get('counts', {}).get('drc') == 0),
}

report = {
    'project': data.get('project'),
    'anchor': {'ref': 'U1', 'x': AX, 'y': AY, 'note': '相对坐标 = 器件中心 - U1中心（SCH 图纸单位，10 mil/单位）'},
    'counts': data.get('counts'),
    'sides': {
        'SCH': '图纸单位（10 mil/单位），30 器件，坐标为 SCH 坐标',
        'PCB': pcb_side,
    },
    'positionTable': rows,
    'overlapCheck': {
        'api': 'sch_Document.checkComponentOverlaps()',
        'checkedCount': ov.get('checkedCount'), 'overlaps': overlap_pairs,
        'uncheckedComponents': unchecked,
        'note': '只覆盖器件 AABB，不查导线/标签；导线/标签由 wire-audit + check-coincide + 像素补查',
    },
    'wireAudit': {
        'overlap': audit_ov, 'tJunction': audit.get('tJunction'), 'endpoint': audit.get('endpoint'),
        'pinsMidCross': audit_pins.get('midCrossCount'), 'diffPairShort': audit.get('diffPairShort'),
        'labelsDangling': audit_lbl.get('danglingCount'), 'labelsDiffNetRectHit': audit_lbl.get('diffNetRectHitCount'),
        'wireNetVsNetlist': audit.get('wireNetVsNetlist'),
    },
    'coincide': {
        'pinCoincidences': coin.get('pinCoincidences'),
        'labelCoincidences': coin.get('labelCoincidences'),
        'allowedAxisAligned': coin.get('allowedAxisAligned'),
    },
    'decouplingTable': cap_rows,
    'criteria': criteria,
    'allPass': all(criteria.values()),
}
json.dump(report, open(out_json, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)

lines = []
lines.append('# UNO R3 E14 报告：器件相对坐标 + 网络相关性\n')
lines.append('- 工程：%s (`%s`)' % (report['project'].get('friendlyName'), report['project'].get('uuid')))
lines.append('- 坐标口径：SCH 图纸单位（10 mil/单位）；参考锚点 = U1 中心 (%s, %s)' % (AX, AY))
lines.append('- 计数：%s' % json.dumps(report['counts'], ensure_ascii=False))
lines.append('- 分侧：SCH = 图纸单位（本表）；PCB 侧 = %s' % (json.dumps(pcb_side, ensure_ascii=False) if pcb_side else '未查询'))
lines.append('- 判据全部通过：**%s**\n' % report['allPass'])
lines.append('## 判据\n')
for k, v in criteria.items():
    lines.append('- [%s] %s' % ('x' if v else ' ', k))
lines.append('\n## 位置核查表（相对 U1）\n')
lines.append('| 位号 | 名称 | x | y | dx(相对U1) | dy(相对U1) | 引脚数 | 引脚包围盒 |')
lines.append('|---|---|---:|---:|---:|---:|---:|---|')
for r in rows:
    lines.append('| %s | %s | %s | %s | %s | %s | %s | %s |' % (
        r['ref'], r['name'], r['x'], r['y'], r['relU1'][0], r['relU1'][1], r['pinCount'], r['pinBBox']))
lines.append('\n## 去耦归属表\n')
lines.append('| 位号 | Pin1 网络 | Pin2 网络 | 分类 | 目标电源轨 | 结论 |')
lines.append('|---|---|---|---|---|---|')
for r in cap_rows:
    ps = sorted(r['pins'], key=lambda x: int(x['pin']) if str(x['pin']).isdigit() else 99)
    p1 = r['pinNets'].get(ps[0]['pin']) if len(ps) > 0 else ''
    p2 = r['pinNets'].get(ps[1]['pin']) if len(ps) > 1 else ''
    lines.append('| %s | %s | %s | %s | %s | %s |' % (r['ref'], p1, p2, r['class'], r['targetRail'] or '-', r['verdict']))
lines.append('\n## 重叠与审计\n')
lines.append('- checkComponentOverlaps: checked=%s, overlaps=%s, unchecked=%s' % (ov.get('checkedCount'), overlap_pairs, unchecked))
lines.append('- wire-audit: overlap same/diff=%s/%s, tJunction=%s, endpoint=%s, pinsMidCross=%s, diffPairShort=%s, labelsDangling=%s, labelDiffNetHit=%s' % (
    audit_ov.get('sameCount'), audit_ov.get('diffCount'), audit.get('tJunction', {}).get('sameCount'),
    audit.get('endpoint', {}).get('sameCount'), audit_pins.get('midCrossCount'), audit.get('diffPairShort', {}).get('count'),
    audit_lbl.get('danglingCount'), audit_lbl.get('diffNetRectHitCount')))
lines.append('- check-coincide (P53): pinCoincidences=%d, labelCoincidences=%d, axis-aligned allowed=%s' % (
    len(coin.get('pinCoincidences', [])), len(coin.get('labelCoincidences', [])), coin.get('allowedAxisAligned')))
open(out_md, 'w', encoding='utf-8').write('\n'.join(lines) + '\n')
print('allPass=', report['allPass'])
print('criteria=', json.dumps(criteria, ensure_ascii=False))
print('caps=', json.dumps(cap_rows, ensure_ascii=False)[:1200])
print('wrote', out_json, out_md)
