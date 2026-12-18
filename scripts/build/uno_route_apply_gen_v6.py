# -*- coding: utf-8 -*-
"""由 design/uno-route-plan-v6.json + design/uno-layout-v6-positions.json 生成整页重排+重布脚本
scripts/build/uno-v6-apply-p{1,2,3}.js

流程：打开并激活页 → 删该页全部导线（连同其 Name 标签）→ 按 v6 位置/旋转移动器件
      → 建 kept 桩线（原桩线，单脚网络）→ 建 routed 走线（同簇同网仅第一条 seed net）
      → 等 1.5s → DRC → save
"""
import json

ROOT = 'D:/666Workplace/LCEDA-Pro/'
PLAN = json.load(open(ROOT + 'design/uno-route-plan-v6.json', encoding='utf-8'))
POS = json.load(open(ROOT + 'design/uno-layout-v6-positions.json', encoding='utf-8'))['positions']
GEOM = json.load(open(ROOT + 'design/uno-mp-geom-now.json', encoding='utf-8'))['value']['pages']
PID = '50890104b60a4ad58b9ec7504028c606'

JS = r"""// 自动生成：UNO R3 布局 v6（按核心引脚朝向摆放）+ 簇内走线 route-v6，整页重建 %(tag)s（%(name)s）
// 删除旧线 → 移动/旋转器件 → 重建 kept 桩线 → 建 routed 走线 → DRC → save
const PAGE_UUID = '%(uuid)s';
const PAGE_NAME = '%(name)s';
const MOVES = %(moves)s;
const KEPT = %(kept)s;
const ROUTES = %(routes)s;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const out = { tag: '%(tag)s', moved: 0, moveErr: [], created: 0, keptCreated: 0, keptErr: [], routeErr: [], steps: [] };
try {
  const TAB = PAGE_UUID + '@%(pid)s';
  const op = await eda.dmt_EditorControl.openDocument(PAGE_UUID).catch((e) => 'ERR ' + String(e).slice(0, 80));
  const rd = await eda.dmt_EditorControl.waitForDocumentReady(TAB, 20000).catch((e) => 'ERR ' + String(e).slice(0, 80));
  out.act = await eda.dmt_EditorControl.activateDocument(TAB).catch((e) => 'ERR ' + String(e).slice(0, 80));
  await sleep(1000);
  const cur = await eda.dmt_Schematic.getCurrentSchematicPageInfo();
  out.page = cur && cur.name; out.curUuid = cur && cur.uuid; out.open = op; out.ready = rd;
  if (!cur || cur.uuid !== PAGE_UUID) throw new Error('NOT_ACTIVE_PAGE:' + (cur && cur.name));
  // 1) 删除旧线（Name 标签随之删除）
  const ws0 = (await eda.sch_PrimitiveWire.getAll()) || [];
  out.wiresBefore = ws0.length;
  const wids = ws0.map((w) => w.primitiveId);
  out.wireDel = wids.length ? await eda.sch_PrimitiveWire.delete(wids).catch((e) => 'ERR ' + String(e).slice(0, 100)) : null;
  await sleep(1200);
  out.wiresAfterDel = ((await eda.sch_PrimitiveWire.getAll()) || []).length;
  // 2) 移动/旋转器件
  for (let i = 0; i < MOVES.length; i++) {
    const m = MOVES[i];
    try {
      const r = await eda.sch_PrimitiveComponent.modify(m.id, { x: m.x, y: m.y, rotation: m.rot });
      if (r) out.moved++; else out.moveErr.push([m.ref, String(r).slice(0, 60)]);
    } catch (e) { out.moveErr.push([m.ref, String(e).slice(0, 100)]); }
    await sleep(90);
  }
  await sleep(1200);
  // 3) kept 桩线（单脚网络原桩线+标签）
  for (let i = 0; i < KEPT.length; i++) {
    const k = KEPT[i];
    try {
      const w = await eda.sch_PrimitiveWire.create(k.segs, k.net);
      if (w && (w.primitiveId || typeof w === 'string')) out.keptCreated++;
      else out.keptErr.push([k.net, k.segs, String(w).slice(0, 60)]);
    } catch (e) { out.keptErr.push([k.net, k.segs, String(e).slice(0, 100)]); }
    await sleep(120);
  }
  await sleep(500);
  // 4) routed 走线：同簇同网仅第一条传 net 作为 Name 种子
  for (let i = 0; i < ROUTES.length; i++) {
    const r = ROUTES[i];
    try {
      const w = r.seed ? await eda.sch_PrimitiveWire.create(r.segs, r.net)
                       : await eda.sch_PrimitiveWire.create(r.segs);
      if (w && (w.primitiveId || typeof w === 'string')) out.created++;
      else out.routeErr.push([r.net, r.segs, String(w).slice(0, 60)]);
    } catch (e) { out.routeErr.push([r.net, r.segs, String(e).slice(0, 120)]); }
    await sleep(120);
  }
  await sleep(1500);
  out.wiresAfter = ((await eda.sch_PrimitiveWire.getAll()) || []).length;
  out.expected = KEPT.length + ROUTES.length;
  const drc = await eda.sch_Drc.check(true, false, true).catch((e) => 'ERR ' + String(e).slice(0, 80));
  out.drcN = Array.isArray(drc) ? drc.length : String(drc).slice(0, 80);
  out.drcHead = Array.isArray(drc) ? drc.slice(0, 10).map((e) => e.type + ':' + (e.rule || '')) : [];
  out.save = await eda.sch_Document.save().catch((e) => 'ERR ' + String(e).slice(0, 80));
} catch (e) { out.err = String((e && e.stack) || e).slice(0, 400); }
return out;
"""

for tag, pg in PLAN['pages'].items():
    ids = {c['des']: c['id'] for c in GEOM[tag]['comps'] if c.get('des')}
    moves = []
    for ref, p in POS.items():
        if ref in ids:
            moves.append({'id': ids[ref], 'ref': ref, 'x': p['x'], 'y': p['y'], 'rot': p['rot']})
    real_comps = [c for c in GEOM[tag]['comps'] if c.get('des')]
    assert len(moves) == len(real_comps), (tag, len(moves), len(real_comps))
    kept = []
    for cl in pg['clusters']:
        for k in cl['kept_wires']:
            kept.append({'net': k['net'], 'segs': k['segs']})
    routes = []
    for cl in pg['clusters']:
        seeded = set()
        for rc in cl['route_calls']:
            for pl in rc['polylines']:
                seed = rc['net'] not in seeded
                seeded.add(rc['net'])
                routes.append({'net': rc['net'], 'segs': pl, 'seed': seed})
    js = JS % {'tag': tag, 'name': pg['name'], 'uuid': pg['uuid'], 'pid': PID,
               'moves': json.dumps(moves, ensure_ascii=False),
               'kept': json.dumps(kept, ensure_ascii=False),
               'routes': json.dumps(routes, ensure_ascii=False)}
    path = ROOT + 'scripts/build/uno-v6-apply-%s.js' % tag.lower()
    open(path, 'w', encoding='utf-8').write(js)
    print('written', path, 'moves', len(moves), 'kept', len(kept), 'routes', len(routes))
