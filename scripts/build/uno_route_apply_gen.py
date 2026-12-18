# -*- coding: utf-8 -*-
"""由 design/uno-route-plan-v1.json 生成逐页前端重建脚本 scripts/build/uno-route-apply-p{1,2,3}.js
步骤：激活页断言 → 删除所有旧导线 → 重建保留桩线 → 按簇创建正交走线 → save
（标签清理/定位由后续 uno-route-labels-pN.js 处理，便于先观察 EDA 自动标签）
"""
import json

ROOT = 'D:/666Workplace/LCEDA-Pro/'
PLAN = json.load(open(ROOT + 'design/uno-route-plan-v1.json', encoding='utf-8'))
PID = '50890104b60a4ad58b9ec7504028c606'

for tag, pg in PLAN['pages'].items():
    kept = []
    for cl in pg['clusters']:
        for k in cl['kept_wires']:
            kept.append({'net': k['net'], 'segs': k['segs']})
    routes = []
    for cl in pg['clusters']:
        # 同一簇同一 net 只在首条折线传 net 播种网络名；后续折线靠端点并入同组自动继承，
        # 避免每次 create 都追加一个 Name 属性导致 DRC ONENETNAME（一个网络多个名称）
        seeded = set()
        for rc in cl['route_calls']:
            for pl in rc['polylines']:
                seed = rc['net'] not in seeded
                seeded.add(rc['net'])
                routes.append({'net': rc['net'], 'segs': pl, 'seed': seed})
    js = r"""// 自动生成：UNO R3 簇内走线重建 %(tag)s（%(name)s）
// 删旧导线 → 重建保留单引脚桩线 → 按计划创建簇内连接走线 → save
const PAGE_UUID = '%(uuid)s';
const PAGE_NAME = '%(name)s';
const KEPT = %(kept)s;
const ROUTES = %(routes)s;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const out = { tag: '%(tag)s', created: 0, keptCreated: 0, keptErr: [], routeErr: [], steps: [] };
try {
  const TAB = PAGE_UUID + '@%(pid)s';
  const op = await eda.dmt_EditorControl.openDocument(PAGE_UUID).catch((e) => 'ERR ' + String(e).slice(0, 80));
  const rd = await eda.dmt_EditorControl.waitForDocumentReady(TAB, 20000).catch((e) => 'ERR ' + String(e).slice(0, 80));
  out.act = await eda.dmt_EditorControl.activateDocument(TAB).catch((e) => 'ERR ' + String(e).slice(0, 80));
  await sleep(1000);
  const cur = await eda.dmt_Schematic.getCurrentSchematicPageInfo();
  out.page = cur && cur.name; out.curUuid = cur && cur.uuid; out.open = op; out.ready = rd;
  if (!cur || cur.uuid !== PAGE_UUID) throw new Error('NOT_ACTIVE_PAGE:' + (cur && cur.name));
  // 1) 删旧导线（带 net 的 Name 标签随线删除）
  const ws0 = (await eda.sch_PrimitiveWire.getAll()) || [];
  out.wiresBefore = ws0.length;
  const wids = ws0.map((w) => w.primitiveId);
  out.wireDel = wids.length ? await eda.sch_PrimitiveWire.delete(wids).catch((e) => 'ERR ' + String(e).slice(0, 100)) : null;
  await sleep(1200);
  out.wiresAfterDel = ((await eda.sch_PrimitiveWire.getAll()) || []).length;
  // 2) 重建保留单引脚桩线（原坐标）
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
  // 3) 创建簇内连接走线（同一 net 的多次 create 会并入同一 WIRE 组，端点落段内时自动打断）
  //    仅首条传 net（播种唯一一个 Name 属性），后续不传 net 自动继承，避免 ONENETNAME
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
""" % {'tag': tag, 'name': pg['name'], 'uuid': pg['uuid'], 'pid': PID,
       'kept': json.dumps(kept, ensure_ascii=False),
       'routes': json.dumps(routes, ensure_ascii=False)}
    path = ROOT + 'scripts/build/uno-route-apply-%s.js' % tag.lower()
    open(path, 'w', encoding='utf-8').write(js)
    print('written', path, 'kept', len(kept), 'routes', len(routes))
