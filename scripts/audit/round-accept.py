#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
round-accept.py —— 一轮改动的离线验收闸门（单命令汇总五层证据）

用法：
  python scripts/audit/round-accept.py \
    --pre  design/snapshots/pre-usb-opt.json \
    --post design/snapshots/after-usb-opt2.json \
    --audit design/uno-usb-opt2-after-audit.json \
    --graph design/uno-usb-opt2-after-graph.json \
    --coincide design/uno-usb-opt2-after-coincide.json \
    [--out design/xxx-accept.json] [--max-drc 0] [--b1-fail] [--skip-blind]

判据（AGENTS 身份 2 验收闭环 / playbook P69）：
  L2 电气  post vs pre netMap 逐键一致（默认 0 diff，可用 --allow-net-diff N 放宽为计数上限）
  L4 DRC   post.drc.total <= max-drc（默认 0）
  几何      wire-audit 的 overlap/tJunction/endpoint/crossing 全 0、diffPairShort 0、labels dangling 0、
            wireNetVsNetlist 无缺网/空网；旧脚本 pins.midCross 只记提示（分支组伪斜线，P69/B-8）
  真几何    wire-graph-audit（源 LINE）：非正交/跨组重叠/T 接/端点重合/交叉/multiNetGroups/引脚中段接触全 0，
            且 graphs.counts.wires 与 post.doc.wireCount 一致
  重合      check-coincide ok（引脚/标签 0 重合）
  盲检      blind-check（由本脚本转调）：OFFWIRE / CLASH* / COLUMN_IRREGULAR / UNNAMED 必须 0；
            ORPHAN(B1)：父级是仍存在的器件（netflag 符号 Name 伪影）可放行并计数，父级不存在的陈旧残留判 FAIL
  渲染      脚本无法自动判定「压字/压线」，须另跑 render_page.py 目检并在结果里留图
"""
import argparse
import ast
import json
import re
import subprocess
import sys
from pathlib import Path


def load_json(path):
    raw = Path(path).read_text(encoding='utf-8', errors='ignore')
    i = raw.find('{')
    obj, _ = json.JSONDecoder().raw_decode(raw[i:])
    return obj.get('value', obj) if isinstance(obj, dict) and 'value' in obj and isinstance(obj.get('value'), dict) else obj


def load_snapshot(path):
    d = json.loads(Path(path).read_text(encoding='utf-8', errors='ignore'))
    return d.get('value', d)


def netmap_diff(a, b):
    added = sorted(set(b) - set(a))
    removed = sorted(set(a) - set(b))
    changed = []
    for k in sorted(set(a) & set(b)):
        sa, sb = set(a[k]), set(b[k])
        if sa != sb:
            changed.append({'net': k, 'plus': sorted(sb - sa), 'minus': sorted(sa - sb)})
    return {'addedNets': added, 'removedNets': removed, 'changedNets': changed,
            'diffKeys': len(added) + len(removed) + len(changed)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--pre', required=True)
    ap.add_argument('--post', required=True)
    ap.add_argument('--audit', required=True)
    ap.add_argument('--graph', default=None)
    ap.add_argument('--coincide', default=None)
    ap.add_argument('--out', default=None)
    ap.add_argument('--max-drc', type=int, default=0)
    ap.add_argument('--allow-net-diff', type=int, default=0)
    ap.add_argument('--b1-fail', action='store_true')
    ap.add_argument('--skip-blind', action='store_true')
    args = ap.parse_args()

    pre = load_snapshot(args.pre)
    post = load_snapshot(args.post)
    audit = load_json(args.audit)
    graph = load_json(args.graph) if args.graph else None
    coincide = load_json(args.coincide) if args.coincide else None

    checks = {}
    issues = []
    warnings = []

    def check(name, ok, detail):
        checks[name] = {'pass': bool(ok), 'detail': detail}
        if not ok:
            issues.append({'check': name, 'detail': detail})

    # 1) L2 电气：netMap 逐键
    nd = netmap_diff(pre.get('netMap', {}), post.get('netMap', {}))
    check('netmap_key_diff', nd['diffKeys'] <= args.allow_net_diff,
          {'diffKeys': nd['diffKeys'], 'allowed': args.allow_net_diff, **nd})

    # 2) 快照计数（记录，不硬判；segCount/componentCount 允许因符号/线段形状变化）
    da, db = pre.get('doc', {}), post.get('doc', {})
    counts = {k: {'pre': da.get(k), 'post': db.get(k)} for k in
              ['wireCount', 'segCount', 'componentCount', 'labelCount', 'netCount', 'connCount']}

    # 3) DRC
    drc_total = (post.get('drc') or {}).get('total')
    check('drc_clean', drc_total is not None and drc_total <= args.max_drc,
          {'pre': (pre.get('drc') or {}).get('total'), 'post': drc_total, 'max': args.max_drc,
           'postByType': (post.get('drc') or {}).get('byType')})

    # 4) 旧 wire-audit（几何/电气判据）
    ov, tj, ep, cr = (audit.get(k, {}) for k in ('overlap', 'tJunction', 'endpoint', 'crossing'))
    ov_n = (ov.get('sameCount', 0), ov.get('diffCount', 0))
    tj_n = (tj.get('sameCount', 0), tj.get('diffCount', 0))
    ep_n = (ep.get('sameCount', 0), ep.get('diffCount', 0))
    cr_n = (cr.get('sameCount', 0), cr.get('diffCount', 0))
    check('audit_geometry_zero',
          all(x[0] == 0 and x[1] == 0 for x in (ov_n, tj_n, ep_n, cr_n)),
          {'overlap(same,diff)': ov_n, 'tJunction': tj_n, 'endpoint': ep_n, 'crossing': cr_n})
    dps = (audit.get('diffPairShort') or {}).get('count', 0)
    check('audit_diff_pair_short_zero', dps == 0, {'count': dps})
    labels_a = audit.get('labels') or {}
    check('audit_labels_dangling_zero', labels_a.get('danglingCount', 0) == 0,
          {'danglingCount': labels_a.get('danglingCount', 0)})
    wvn = audit.get('wireNetVsNetlist') or {}
    check('audit_wire_net_consistent',
          not wvn.get('declaredButMissing') and not wvn.get('emptyNetWires'),
          {'declaredButMissing': wvn.get('declaredButMissing', []), 'emptyNetWires': wvn.get('emptyNetWires', [])})
    if labels_a.get('diffNetRectHitCount', 0):
        warnings.append({'check': 'labels_coarse_box_hits', 'count': labels_a.get('diffNetRectHitCount'),
                         'note': '±9×±6 粗框命中，可能为文字真实范围不压线的误报（P67/B-6），以渲染目检为准',
                         'items': labels_a.get('diffNetRectHits', [])[:5]})
    mid_cross = (audit.get('pins') or {}).get('midCrossCount', 0)
    if mid_cross:
        warnings.append({'check': 'audit_midCross_nonzero', 'count': mid_cross,
                         'note': '旧 wire-audit 对分支 WIRE 组用 getAll().line 会产生伪斜线（P69/B-8），以 graph 的 pins.midContacts 为准'})

    # 5) 真几何 wire-graph-audit（源 LINE）
    if graph is None:
        check('graph_present', False, '缺少 --graph（wire-graph-audit 输出）：分支组页面的真几何必须核')
    else:
        gerr = graph.get('err')
        check('graph_no_error', not gerr, {'err': gerr})
        counts_g = graph.get('counts') or {}
        pin_contact = (graph.get('pins') or {}).get('midContacts', 0)
        g_ov, g_tj, g_ep, g_cr = (graph.get(k, {}) for k in ('overlap', 'tJunction', 'endpoint', 'crossing'))
        g_sums = {k: (v.get('same', 0), v.get('diff', 0)) for k, v in
                  (('overlap', g_ov), ('tJunction', g_tj), ('endpoint', g_ep), ('crossing', g_cr))}
        check('graph_geometry_zero',
              all(a == 0 and b == 0 for a, b in g_sums.values()) and not graph.get('nonOrthogonal'),
              {'counts': g_sums, 'nonOrthogonal': len(graph.get('nonOrthogonal') or [])})
        check('graph_pins_mid_zero', pin_contact == 0,
              {'midContacts': pin_contact, 'items': (graph.get('pins') or {}).get('midItems', [])[:5]})
        check('graph_single_net_per_group', not graph.get('multiNetGroups'),
              {'multiNetGroups': graph.get('multiNetGroups', [])})
        check('graph_wire_count_matches_snapshot', counts_g.get('wires') == db.get('wireCount'),
              {'graphWires': counts_g.get('wires'), 'snapshotWireCount': db.get('wireCount'),
               'lines': counts_g.get('lines'), 'groupsWithLines': counts_g.get('groupsWithLines'),
               'multiLineGroups': counts_g.get('multiLineGroups')})

    # 6) check-coincide
    if coincide is None:
        check('coincide_present', False, '缺少 --coincide（check-coincide 输出）')
    else:
        pc = len(coincide.get('pinCoincidences') or [])
        lc = len(coincide.get('labelCoincidences') or [])
        check('coincide_ok', bool(coincide.get('ok')) and pc == 0 and lc == 0,
              {'ok': coincide.get('ok'), 'pinCount': coincide.get('pinCount'), 'labelCount': coincide.get('labelCount'),
               'pinCoincidences': pc, 'labelCoincidences': lc})

    # 7) 盲检 blind-check（转调）
    blind_summary = None
    if args.skip_blind:
        warnings.append({'check': 'blind_skipped', 'note': '--skip-blind 已跳过盲检'})
    else:
        blind_py = Path(__file__).resolve().parent / 'blind-check.py'
        proc = subprocess.run([sys.executable, str(blind_py), args.post],
                              capture_output=True, text=True, encoding='utf-8', errors='ignore')
        text = proc.stdout or ''
        m = re.search(r'summary:\s*(\{[^}]*\})', text)
        blind_summary = ast.literal_eval(m.group(1)) if m else {}
        b2 = blind_summary.get('OFFWIRE', 0)
        b3 = blind_summary.get('CLASH_SAME_NET', 0) + blind_summary.get('CLASH_DIFF_NET', 0)
        b4 = blind_summary.get('COLUMN_IRREGULAR', 0)
        b5 = blind_summary.get('UNNAMED', 0)
        check('blind_b2_b5_zero', (b2 + b3 + b4 + b5) == 0,
              {'OFFWIRE': b2, 'CLASH': b3, 'COLUMN_IRREGULAR': b4, 'UNNAMED': b5})
        # B1 ORPHAN：父级是仍存在的器件（netflag 符号 Name 伪影）可放行；父级不存在 = 陈旧残留
        comp_ids = {str(c.get('id')) for c in (post.get('comps') or [])}
        lines = text.splitlines()
        orphans = []
        for i, ln in enumerate(lines):
            mm = re.match(r'\s*\[B1\]\s+ORPHAN\s+(\S+)\s+(.*)$', ln)
            if not mm:
                continue
            parent = None
            if i + 1 < len(lines):
                dm = re.search(r'detail:\s*(\S+)\s*\|', lines[i + 1])
                if dm:
                    parent = dm.group(1)
            orphans.append({'id': mm.group(1), 'text': mm.group(2).strip(), 'parent': parent,
                            'parentAlive': parent in comp_ids if parent else False})
        stale = [o for o in orphans if not o['parentAlive']]
        check('blind_b1_not_stale', len(stale) == 0 if not args.b1_fail else len(orphans) == 0,
              {'orphanTotal': len(orphans), 'stale': stale[:10],
               'symbolNameArtifacts': len(orphans) - len(stale),
               'note': 'netflag 符号的可见 Name 属性会被盲检列为 ORPHAN（父级为器件，非导线）；陈旧残留（父级不在器件表）判 FAIL'})
        if orphans and not stale:
            warnings.append({'check': 'blind_B1_netflag_artifact', 'count': len(orphans),
                             'note': '全部为现存器件的 Name 属性（netflag 符号文字），非导线标签悬空'})

    verdict = 'PASS' if all(c['pass'] for c in checks.values()) else 'FAIL'
    report = {
        'verdict': verdict,
        'inputs': {'pre': args.pre, 'post': args.post, 'audit': args.audit, 'graph': args.graph, 'coincide': args.coincide},
        'snapshotCounts': counts,
        'netmapDiff': nd,
        'checks': checks,
        'warnings': warnings,
        'issues': issues,
        'blindSummary': blind_summary,
        'renderNote': '脚本不判读渲染图；须另跑 scripts/audit/render_page.py --region ... --out design/shots/... 目检并保留截图',
    }
    if args.out:
        Path(args.out).write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding='utf-8')

    # 人类可读摘要
    print(f"verdict: {verdict}")
    print(f"snapshot: {args.post} | wire {db.get('wireCount')} / net {db.get('netCount')} / conn {db.get('connCount')} / DRC {drc_total}")
    print(f"netMap vs pre: diffKeys={nd['diffKeys']} (added {len(nd['addedNets'])}, removed {len(nd['removedNets'])}, changed {len(nd['changedNets'])})")
    for name, c in checks.items():
        print(f"  [{'PASS' if c['pass'] else 'FAIL'}] {name}: {json.dumps(c['detail'], ensure_ascii=False)[:260]}")
    for w in warnings:
        print(f"  [WARN] {w['check']}: {json.dumps({k: v for k, v in w.items() if k != 'check'}, ensure_ascii=False)[:200]}")
    if issues:
        print('issues:')
        for it in issues:
            print(f"  - {it['check']}: {json.dumps(it['detail'], ensure_ascii=False)[:240]}")
    if args.out:
        print(f"report: {args.out}")
    sys.exit(0 if verdict == 'PASS' else 1)


if __name__ == '__main__':
    main()
