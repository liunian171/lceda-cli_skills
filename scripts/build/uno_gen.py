#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""从 design/uno-plan.json 生成三段可执行 CLI 脚本：A 放器件 / B 画桩线 / C 置NC+验收"""
import json

PLAN = json.load(open(r'D:/666Workplace/LCEDA-Pro/design/uno-plan.json', encoding='utf-8'))
OUT = r'D:/666Workplace/LCEDA-Pro/scripts/build/'
PID = '50890104b60a4ad58b9ec7504028c606'

comps = PLAN['components']
stubs = PLAN['stubs']
unused = [u for u in PLAN['unused']]

# ---------- A：放器件 ----------
A = f"""// 自动生成：UNO R3 最小系统板 · A 段（放置 {len(comps)} 个器件）
const PID = '{PID}';
const base = {{ projectId: PID, schematicName: 'Schematic1', pageName: 'P1' }};
const COMPS = {json.dumps([{ 'ref': c['ref'], 'lcsc': c['lcsc'], 'x': c['x'], 'y': c['y'] } for c in comps], ensure_ascii=False)};
const out = {{ tag: 'buildA', ok: [], fail: [] }};
for (const c of COMPS) {{
  try {{
    const dev = await eda.lib_Device.getByLcscIds(c.lcsc);
    if (!dev) {{ out.fail.push([c.ref, 'DEV_NULL']); continue; }}
    const r = await eda.sch_SourcePrimitiveComponent.add({{
      ...base, libraryUuid: dev.libraryUuid, name: dev.name,
      x: c.x, y: c.y, designator: c.ref, rotation: 0, mirror: false,
    }});
    if (r.ok) out.ok.push({{ ref: c.ref, id: r.value.primitiveId, name: dev.name }});
    else out.fail.push([c.ref, r.error.code, r.error.message]);
  }} catch (e) {{ out.fail.push([c.ref, 'THROW', String(e && e.message)]); }}
}}
await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);
await eda.sch_SourceDocument.waitForPersistReady().catch(() => null);
out.count = (await eda.sch_PrimitiveComponent.getAll()).length;
return out;
"""
open(OUT + 'uno-r3-build-a.js', 'w', encoding='utf-8').write(A)

# ---------- B：画桩线 ----------
B = f"""// 自动生成：UNO R3 最小系统板 · B 段（画 {len(stubs)} 根带网络名的桩线）
const PID = '{PID}';
const base = {{ projectId: PID, schematicName: 'Schematic1', pageName: 'P1' }};
const STUBS = {json.dumps([[s['ref'], s['pin'], s['net'], s['x1'], s['y1'], s['x2'], s['y2']] for s in stubs], ensure_ascii=False)};
const out = {{ tag: 'buildB', ok: 0, fail: [] }};
for (const [ref, pin, net, x1, y1, x2, y2] of STUBS) {{
  try {{
    const r = await eda.sch_SourcePrimitiveWire.add({{ ...base, line: [[x1, y1, x2, y2]], net }});
    if (r.ok) out.ok++; else out.fail.push([ref, pin, net, r.error.code]);
  }} catch (e) {{ out.fail.push([ref, pin, net, 'THROW', String(e && e.message)]); }}
}}
await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);
await eda.sch_SourceDocument.waitForPersistReady().catch(() => null);
out.wireCount = (await eda.sch_PrimitiveWire.getAll()).length;
return out;
"""
open(OUT + 'uno-r3-build-b.js', 'w', encoding='utf-8').write(B)

# ---------- C：NC + 验收 ----------
exp = {}
for s in stubs:
    exp.setdefault(s['net'], []).append(s['ref'] + '.' + s['pin'])
for k in exp:
    exp[k].sort()

C = f"""// 自动生成：UNO R3 最小系统板 · C 段（标 NC + 网表/DRC 验收）
const PID = '{PID}';
const base = {{ projectId: PID, schematicName: 'Schematic1', pageName: 'P1' }};
const UNUSED = {json.dumps([[u[0], u[1]] for u in unused], ensure_ascii=False)};
const EXPECT = {json.dumps(exp, ensure_ascii=False)};
const DESIGN = {json.dumps({c['ref']: c['lcsc'] for c in comps}, ensure_ascii=False)};
const out = {{ tag: 'buildC' }};

// 1) 未使用引脚打 NC：先取各器件 pinId
const comps = await eda.sch_PrimitiveComponent.getAll();
out.compCount = comps.length;
const compMap = {{}};
for (const c of comps) {{
  const des = c.getState_Designator();
  if (des && DESIGN[des]) compMap[des] = c.getState_PrimitiveId();
}}
out.missingComp = Object.keys(DESIGN).filter(d => !compMap[d]);

const pinIdMap = {{}};
for (const des of Object.keys(compMap)) {{
  const g = await eda.sch_SourcePin.getGeometry({{ ...base, primitiveId: compMap[des] }});
  if (g.ok) for (const p of g.value) pinIdMap[des + '.' + p.pinNumber] = p.pinId;
}}
out.ncDone = 0; out.ncFail = [];
for (const [ref, pin] of UNUSED) {{
  const pinId = pinIdMap[ref + '.' + pin];
  if (!pinId) {{ out.ncFail.push([ref, pin, 'NO_PINID']); continue; }}
  const r = await eda.sch_SourcePin.setNoConnect({{ ...base, primitiveId: compMap[ref], pinId, noConnect: true }});
  if (r.ok) out.ncDone++; else out.ncFail.push([ref, pin, r.error.code]);
}}

await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);
await eda.sch_SourceDocument.waitForPersistReady().catch(() => null);

// 2) 网表 netMap
const nl = JSON.parse(await eda.sch_Netlist.getNetlist());
const netMap = {{}};
for (const k of Object.keys(nl.components || {{}})) {{
  const p = nl.components[k].props || {{}}, des = p['Designator'] || '?';
  for (const [pin, info] of Object.entries(nl.components[k].pinInfoMap || {{}})) {{
    const n = info.net; if (n) (netMap[n] = netMap[n] || []).push(des + '.' + (info.number || pin));
  }}
}}
for (const n of Object.keys(netMap)) netMap[n].sort();

// 3) 与期望逐键比对
const diffs = [];
for (const n of Object.keys(EXPECT)) {{
  const a = (EXPECT[n] || []).join(','), b = (netMap[n] || []).join(',');
  if (a !== b) diffs.push({{ net: n, expect: a, actual: b }});
}}
for (const n of Object.keys(netMap)) if (!EXPECT[n]) diffs.push({{ net: n, expect: null, actual: (netMap[n] || []).join(',') }});
out.netCount = Object.keys(netMap).length;
out.expectNetCount = Object.keys(EXPECT).length;
out.diffs = diffs;
out.netMap = netMap;

// 4) DRC
const drc = await eda.sch_Drc.check(true, false, true);
out.drc = Array.isArray(drc) ? {{ n: drc.length, items: drc.map(d => ({{ type: d.type, rule: d.rule, net: d.net }})) }} : {{ raw: drc }};
out.wireCount = (await eda.sch_PrimitiveWire.getAll()).length;
return out;
"""
open(OUT + 'uno-r3-build-c.js', 'w', encoding='utf-8').write(C)
print('generated: build-a', len(comps), 'comps | build-b', len(stubs), 'stubs | build-c', len(unused), 'nc,', len(exp), 'nets')
