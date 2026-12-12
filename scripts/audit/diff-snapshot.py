#!/usr/bin/env python3
"""
diff-snapshot.py —— 两个快照的语义化 diff（改动前 vs 改动后）

用法: python scripts/audit/diff-snapshot.py before.json after.json

输出四组差异，按「能不能作为证据」排序：
  L2 电气  netMap 增删 / 成员变化        ← 硬证据，必须解释每一条
  L1 身份  导线 id 增删、标签 id 增删、标签 parent 迁移  ← 指认"谁被改了"
  L1 聚合  一根线上挂几个名字（>1 = 一名多网，短接前兆）
  L3 视觉  标签坐标漂移、导线几何变化     ← 最弱，只作辅助
"""
import json
import sys
from collections import defaultdict


def load(p):
    raw = open(p, encoding='utf-8', errors='ignore').read()
    i = raw.find('{')
    obj, _ = json.JSONDecoder().raw_decode(raw[i:])
    return obj.get('value', obj)


def main(a_path, b_path):
    a, b = load(a_path), load(b_path)
    print(f"A = {a.get('tag') or a_path}")
    print(f"B = {b.get('tag') or b_path}")
    da, db = a['doc'], b['doc']
    print("\n=== 0. 计数 ===")
    for k in ['wireCount', 'segCount', 'componentCount', 'labelCount', 'netCount', 'connCount']:
        va, vb = da.get(k), db.get(k)
        flag = '✓' if va == vb else ('↑' if (vb or 0) > (va or 0) else '↓')
        print(f"  {k:14} {va:>6} -> {vb:>6}  {flag if va != vb else ''}")
    print(f"  DRC            {a.get('drc', {}).get('total')} -> {b.get('drc', {}).get('total')} "
          f"{a.get('drc', {}).get('byType')} -> {b.get('drc', {}).get('byType')}")

    na, nb = a.get('netMap', {}), b.get('netMap', {})
    print("\n=== L2 电气（硬证据：每条都必须能解释）===")
    gone, new = set(na) - set(nb), set(nb) - set(na)
    print(f"  网络数 {len(na)} -> {len(nb)}")
    for k in sorted(gone):
        print(f"  - 消失 {k}: {na[k]}")
    for k in sorted(new):
        print(f"  + 新增 {k}: {nb[k]}")
    changed = 0
    for k in sorted(set(na) & set(nb)):
        if sorted(na[k]) != sorted(nb[k]):
            changed += 1
            add = sorted(set(nb[k]) - set(na[k]))
            rm = sorted(set(na[k]) - set(nb[k]))
            print(f"  * {k}: +{add} -{rm}")
    if not (gone or new or changed):
        print("  ✓ netMap 逐键完全一致")

    print("\n=== L1 身份 ===")
    wa = {w['id']: w for w in a.get('wires', [])}
    wb = {w['id']: w for w in b.get('wires', [])}
    print(f"  导线 id: 消失 {sorted(set(wa)-set(wb))}")
    print(f"           新增 {sorted(set(wb)-set(wa))}")
    geo = [k for k in set(wa) & set(wb) if wa[k]['segs'] != wb[k]['segs'] or wa[k]['net'] != wb[k]['net']]
    print(f"  几何/网络变化 {len(geo)} 根: {geo[:12]}{' …' if len(geo) > 12 else ''}")

    la = {l['id']: l for l in a.get('labels', [])}
    lb = {l['id']: l for l in b.get('labels', [])}
    print(f"  标签 id: 消失 {sorted(set(la)-set(lb))}")
    print(f"           新增 {sorted(set(lb)-set(la))}")
    move = [(k, la[k].get('parent'), lb[k].get('parent')) for k in set(la) & set(lb)
            if la[k].get('parent') != lb[k].get('parent')]
    if move:
        print("  ★ 标签 parent 迁移（本次故障就是这一类，坐标不会变）:")
        for k, p1, p2 in move:
            print(f"      {la[k]['text']:8} {k}: {p1} -> {p2}")
    else:
        print("  标签 parent 无迁移")

    print("\n=== L1 聚合：一根线上挂几个网络名（>1 即一名多网）===")
    for tag, s in (('A', b if False else a), ('B', b)):
        m = defaultdict(list)
        for l in s.get('labels', []):
            if l.get('key') == 'Name' and l.get('parent'):
                m[l['parent']].append(l['text'])
        bad = {k: v for k, v in m.items() if len(v) > 1}
        print(f"  {tag}: {bad if bad else '无（每根线至多一个 Name）'}")

    print("\n=== L3 视觉（最弱，仅辅助）===")
    drift = [(k, la[k].get('x'), la[k].get('y'), lb[k].get('x'), lb[k].get('y'))
             for k in set(la) & set(lb)
             if (la[k].get('x'), la[k].get('y')) != (lb[k].get('x'), lb[k].get('y'))]
    print(f"  标签坐标漂移 {len(drift)} 个: {drift[:8]}")
    if not drift and (move or gone or new):
        print("  注意：坐标没动但有身份变化 → 只看坐标会漏报（这正是本次情况）")


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
