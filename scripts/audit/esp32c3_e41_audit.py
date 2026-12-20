#!/usr/bin/env python3
"""L-078 ESP32-C3 整改后只读审计（不依赖生成器自评）。

输入：
  --probe   scripts/audit/esp32c3-e41-probe.js 的原始信封 JSON
  --snap-dir  e41-final 目录（snapshot-P1..P3.json）
  --out     输出 JSON
检查四类用户反馈是否在活页数据中清零：
  ① netflag 本体与来线同侧/压线；
  ② 单引脚 + 单 netflag 导线组是否多段折线；
  ③ 去耦电容非地端是否在 GND 上方且同 x（world pin + netMap，不只看 rot）；
  ④ 内部短接组是否仅一个代表脚入网 + 余脚显式 NC（NC 不在 netMap），并与 6 NC/97 连接预期核对。
"""
import argparse
import json
from collections import defaultdict
from pathlib import Path

# E42/L-079：SW1/SW2 代表脚改右侧 2/4 脚入网，左侧 1/3 脚显式 NC（原 E41 为 2/4 NC）。
EXPECTED_NC = {'J1.A8', 'J1.B8', 'SW1.1', 'SW1.3', 'SW2.1', 'SW2.3'}
INTERNAL = {'SW1': [['1', '2'], ['3', '4']], 'SW2': [['1', '2'], ['3', '4']]}
GROUND_NAMES = ('GND', 'VSS', 'GROUND', 'EARTH')


def body_vec(flag):
    typ = 'Ground' if any(g in flag['net'].upper() for g in GROUND_NAMES) else 'Power'
    rot = int(flag['rot']) % 360
    base = {'Power': (0, 1), 'Ground': (0, -1)}[typ]
    if rot == 0:
        return base
    if rot == 90:
        return (-base[1], base[0])
    if rot == 180:
        return (-base[0], -base[1])
    if rot == 270:
        return (base[1], -base[0])
    return (0, 0)


def is_ground(net):
    return any(g in str(net).upper() for g in GROUND_NAMES)


def rounded(v):
    return round(float(v), 6)


def audit_page(tag, page, snap, errors):
    wires = snap.get('wires', [])
    netmap = snap.get('netMap', {})
    pin_net = {}
    for net, members in netmap.items():
        for m in members:
            pin_net[m] = net
    # live pin coordinates from probe (keyed REF.pin)
    pins_by_key = {}
    for c in page.get('components', []):
        if not c.get('pins'):
            continue
        for p in c['pins']:
            if p.get('n'):
                pins_by_key[f"{c['ref']}.{p['n']}"] = (rounded(p['x']), rounded(p['y']))
    out = {'page': tag, 'flags': len(page.get('flags', [])), 'flagOverlap': [], 'flagOverlapCount': 0,
           'singlePinFlagGroups': 0, 'flagDoglegViolations': [], 'flagDoglegViolationCount': 0,
           'multiPinBentGroups': 0, 'capacitors': [], 'capPolarityViolations': [],
           'internalShortViolations': [], 'ncMismatches': [], 'actualNc': []}

    # ① flags: body half-plane vs every incident segment of same net/group
    for f in page.get('flags', []):
        ax, ay = rounded(f['x']), rounded(f['y'])
        bvx, bvy = body_vec(f)
        for w in wires:
            if w.get('net') != f['net']:
                continue
            for s in w.get('segs', []):
                if (rounded(s[0]), rounded(s[1])) == (ax, ay):
                    ox, oy = rounded(s[2]), rounded(s[3])
                elif (rounded(s[2]), rounded(s[3])) == (ax, ay):
                    ox, oy = rounded(s[0]), rounded(s[1])
                else:
                    continue
                dx, dy = ox - ax, oy - ay
                # 1-D同侧：竖直来线用 b.y；水平来线用 b.x（rot90/270 才非零）。
                if (abs(dx) < 1e-6 and dy * bvy > 0) or (abs(dy) < 1e-6 and dx * bvx > 0):
                    out['flagOverlap'].append({'net': f['net'], 'flagId': f['id'], 'anchor': [ax, ay], 'rot': f['rot'],
                                               'wireId': w.get('id'), 'wireTo': [ox, oy], 'body': [bvx, bvy]})

    # ②/③ single-pin→single-flag group (bent or too short) and multi-pin bent trees
    flags_at = {(rounded(f['x']), rounded(f['y'])): f for f in page.get('flags', [])}
    for w in wires:
        pts = set()
        for s in w.get('segs', []):
            pts.add((rounded(s[0]), rounded(s[1])))
            pts.add((rounded(s[2]), rounded(s[3])))
        hits = [k for k, xy in pins_by_key.items() if xy in pts]
        fls = [f for xy, f in flags_at.items() if xy in pts]
        segs = w.get('segs', [])
        if len(hits) == 1 and len(fls) == 1:
            out['singlePinFlagGroups'] += 1
            straight = False
            if len(segs) == 1:
                x1, y1, x2, y2 = segs[0]
                straight = ((abs(x1 - x2) < 1e-6 or abs(y1 - y2) < 1e-6) and (max(x1, x2) - min(x1, x2) + max(y1, y2) - min(y1, y2)) >= 20)
            if not straight:
                out['flagDoglegViolations'].append({'wire': w.get('id'), 'net': w.get('net'), 'pin': hits[0],
                                                    'flag': fls[0]['id'], 'segments': len(segs), 'segs': segs})
        elif len(segs) > 1 and len(hits) >= 2:
            out['multiPinBentGroups'] += 1

    # ④ capacitors using live world pins and live netMap
    for c in page.get('components', []):
        if not c['ref'].startswith('C') or len(c.get('pins', [])) < 2:
            continue
        p1 = next((p for p in c['pins'] if p['n'] == '1'), None)
        p2 = next((p for p in c['pins'] if p['n'] == '2'), None)
        if not p1 or not p2:
            continue
        n1 = pin_net.get(c['ref'] + '.1'); n2 = pin_net.get(c['ref'] + '.2')
        rec = {'ref': c['ref'], 'rot': c['rot'], 'pin1': [p1['x'], p1['y']], 'net1': n1,
               'pin2': [p2['x'], p2['y']], 'net2': n2, 'vertical': abs(p1['x'] - p2['x']) < 1e-6,
               'nonGroundAboveGround': None}
        if (is_ground(n1) != is_ground(n2)) and n1 and n2:
            non = p2 if is_ground(n1) else p1
            gnd = p1 if is_ground(n1) else p2
            ok = rec['vertical'] and non['y'] > gnd['y']
            rec['nonGroundAboveGround'] = ok
            if not ok:
                out['capPolarityViolations'].append(rec)
        out['capacitors'].append(rec)

    # ⑤ NC from live pins + internal-short canonical
    nc_keys = set()
    for c in page.get('components', []):
        for p in c.get('pins', []):
            if p.get('nc') is True:
                nc_keys.add(f"{c['ref']}.{p['n']}")
    out['actualNc'] = sorted(nc_keys)
    for m in nc_keys:
        if m in pin_net:
            out['ncMismatches'].append({'pin': m, 'issue': 'NC pin is in net ' + pin_net[m]})
    for ref, groups in INTERNAL.items():
        comp = next((c for c in page.get('components', []) if c['ref'] == ref), None)
        if not comp:
            continue
        for grp in groups:
            members = [f'{ref}.{p}' for p in grp]
            in_nets = [m for m in members if m in pin_net]
            if len(in_nets) > 1:
                out['internalShortViolations'].append({'ref': ref, 'group': grp, 'inNets': in_nets})
            for m in members:
                if m not in pin_net and m not in nc_keys:
                    out['internalShortViolations'].append({'ref': ref, 'pin': m, 'issue': 'not NC'})
    if tag == 'P2':
        if nc_keys != EXPECTED_NC - {'J1.A8', 'J1.B8'}:
            out['ncMismatches'].append({'tag': tag, 'expected': sorted(EXPECTED_NC - {'J1.A8', 'J1.B8'}), 'actual': sorted(nc_keys)})
    elif tag == 'P1':
        if nc_keys != {'J1.A8', 'J1.B8'}:
            out['ncMismatches'].append({'tag': tag, 'expected': ['J1.A8', 'J1.B8'], 'actual': sorted(nc_keys)})
    else:
        if nc_keys:
            out['ncMismatches'].append({'tag': tag, 'expected': [], 'actual': sorted(nc_keys)})

    out['flagOverlapCount'] = len(out['flagOverlap'])
    out['flagDoglegViolationCount'] = len(out['flagDoglegViolations'])
    out['ncCount'] = len(nc_keys)
    out['netCount'] = len(netmap)
    out['connCount'] = sum(len(v) for v in netmap.values())
    out['drc'] = (snap.get('drc') or {}).get('total', None)
    if out['flagOverlapCount']:
        errors.append(f'{tag}: flag body overlaps incoming wire x{out["flagOverlapCount"]}')
    if out['flagDoglegViolationCount']:
        errors.append(f'{tag}: single-pin/single-flag bent or short x{out["flagDoglegViolationCount"]}')
    if out['capPolarityViolations']:
        errors.append(f'{tag}: capacitor polarity violations x{len(out["capPolarityViolations"])}')
    if out['internalShortViolations']:
        errors.append(f'{tag}: internal-short/NC violations x{len(out["internalShortViolations"])}')
    if out['ncMismatches']:
        errors.append(f'{tag}: NC mismatches x{len(out["ncMismatches"])}')
    if out['netCount'] != 25 or out['connCount'] != 97:
        errors.append(f'{tag}: expected 25 nets/97 connections, got {out["netCount"]}/{out["connCount"]}')
    if out['drc'] not in (0, None):
        errors.append(f'{tag}: DRC total {out["drc"]}')
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--probe', required=True)
    ap.add_argument('--snap-dir', required=True)
    ap.add_argument('--out', required=True)
    args = ap.parse_args()
    env = json.loads(Path(args.probe).read_text(encoding='utf-8-sig'))
    probe = env.get('value') or env
    errors = []
    if not probe.get('ok'):
        errors.append('probe not ok: ' + str(probe.get('error')))
    pages = probe.get('pages', {})
    results = {}
    sd = Path(args.snap_dir)
    for tag in ('P1', 'P2', 'P3'):
        snap = json.loads((sd / f'snapshot-{tag}.json').read_text(encoding='utf-8-sig')).get('value') or {}
        results[tag] = audit_page(tag, pages.get(tag, {}), snap, errors)
    actual_nc = sorted(set(sum((r['actualNc'] for r in results.values()), [])))
    if set(actual_nc) != EXPECTED_NC:
        errors.append(f'global NC set mismatch: expected {sorted(EXPECTED_NC)}, got {actual_nc}')
    summary = {'ok': not errors, 'errors': errors, 'expectedNc': sorted(EXPECTED_NC), 'actualNc': actual_nc,
               'totalFlagOverlap': sum(r['flagOverlapCount'] for r in results.values()),
               'totalFlagDoglegViolations': sum(r['flagDoglegViolationCount'] for r in results.values()),
               'totalCapPolarityViolations': sum(len(r['capPolarityViolations']) for r in results.values()),
               'totalInternalShortViolations': sum(len(r['internalShortViolations']) for r in results.values()),
               'totalSinglePinFlagGroups': sum(r['singlePinFlagGroups'] for r in results.values()),
               'pages': results}
    Path(args.out).write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({k: summary[k] for k in ('ok', 'errors', 'actualNc', 'totalFlagOverlap', 'totalFlagDoglegViolations',
                                              'totalCapPolarityViolations', 'totalInternalShortViolations',
                                              'totalSinglePinFlagGroups')}, ensure_ascii=False, indent=2))
    return 0 if summary['ok'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
