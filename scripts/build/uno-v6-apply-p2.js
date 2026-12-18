// 自动生成：UNO R3 布局 v6（按核心引脚朝向摆放）+ 簇内走线 route-v6，整页重建 P2（电源与复位指示）
// 删除旧线 → 移动/旋转器件 → 重建 kept 桩线 → 建 routed 走线 → DRC → save
const PAGE_UUID = '0603b73e03590200';
const PAGE_NAME = '电源与复位指示';
const MOVES = [{"id": "c43d36406083d353", "ref": "U3", "x": 220, "y": 420, "rot": 0}, {"id": "c536c2c9879f7822", "ref": "D1", "x": 110, "y": 440, "rot": 0}, {"id": "e4964c59dd2c8054", "ref": "C7", "x": 110, "y": 340, "rot": 180}, {"id": "a0cb6f2430e5a60f", "ref": "SW1", "x": 480, "y": 420, "rot": 0}, {"id": "3d574f503a8d2f9e", "ref": "R5", "x": 420, "y": 430, "rot": 180}, {"id": "322736b9f4959871", "ref": "C5", "x": 420, "y": 350, "rot": 0}, {"id": "fe1e6f85f1d6abb8", "ref": "R6", "x": 700, "y": 390, "rot": 0}, {"id": "4b0c537525f53a42", "ref": "LED1", "x": 770, "y": 390, "rot": 180}, {"id": "72dca07e82013723", "ref": "LED2", "x": 950, "y": 390, "rot": 180}, {"id": "db0308e21867f071", "ref": "R7", "x": 1030, "y": 400, "rot": 180}];
const KEPT = [{"net": "VIN", "segs": [[90, 440, 30.0, 440.0]]}, {"net": "+5V", "segs": [[400, 430, 340.0, 430.0]]}, {"net": "DTR", "segs": [[400, 350, 340.0, 350.0]]}, {"net": "+5V", "segs": [[680, 390, 620.0, 390.0]]}, {"net": "D13", "segs": [[1050, 400, 1110.0, 400.0]]}];
const ROUTES = [{"net": "+3V3", "segs": [[270.0, 420.0, 275.0, 420.0], [275.0, 420.0, 275.0, 380.0], [275.0, 380.0, 135.0, 380.0], [135.0, 380.0, 135.0, 420.0], [135.0, 420.0, 160.0, 420.0]], "seed": true}, {"net": "+3V3", "segs": [[130.0, 340.0, 135.0, 340.0], [135.0, 340.0, 135.0, 380.0]], "seed": false}, {"net": "+5V", "segs": [[130.0, 440.0, 135.0, 440.0], [135.0, 440.0, 135.0, 430.0], [135.0, 430.0, 130.0, 430.0], [130.0, 430.0, 130.0, 410.0], [130.0, 410.0, 160.0, 410.0]], "seed": true}, {"net": "GND", "segs": [[90.0, 340.0, 85.0, 340.0], [85.0, 340.0, 85.0, 430.0], [85.0, 430.0, 95.0, 430.0], [95.0, 430.0, 95.0, 465.0], [95.0, 465.0, 155.0, 465.0], [155.0, 465.0, 155.0, 430.0], [155.0, 430.0, 160.0, 430.0]], "seed": true}, {"net": "GND", "segs": [[460.0, 400.0, 455.0, 400.0], [455.0, 400.0, 455.0, 380.0], [455.0, 380.0, 545.0, 380.0], [545.0, 380.0, 545.0, 400.0], [545.0, 400.0, 500.0, 400.0]], "seed": true}, {"net": "RESET", "segs": [[460.0, 430.0, 455.0, 430.0], [455.0, 430.0, 455.0, 450.0], [455.0, 450.0, 505.0, 450.0], [505.0, 450.0, 505.0, 430.0], [505.0, 430.0, 500.0, 430.0]], "seed": true}, {"net": "RESET", "segs": [[440.0, 430.0, 455.0, 430.0]], "seed": false}, {"net": "RESET", "segs": [[440.0, 350.0, 445.0, 350.0], [445.0, 350.0, 445.0, 395.0], [445.0, 395.0, 435.0, 395.0], [435.0, 395.0, 435.0, 410.0], [435.0, 410.0, 445.0, 410.0], [445.0, 410.0, 445.0, 430.0]], "seed": false}, {"net": "D13_LED", "segs": [[1010.0, 400.0, 975.0, 400.0], [975.0, 400.0, 975.0, 395.0], [975.0, 395.0, 970.0, 395.0]], "seed": true}, {"net": "GND", "segs": [[930.0, 395.0, 800.0, 395.0], [800.0, 395.0, 800.0, 390.0], [800.0, 390.0, 790.0, 390.0]], "seed": true}, {"net": "PWR_LED", "segs": [[750.0, 390.0, 720.0, 390.0]], "seed": true}];
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const out = { tag: 'P2', moved: 0, moveErr: [], created: 0, keptCreated: 0, keptErr: [], routeErr: [], steps: [] };
try {
  const TAB = PAGE_UUID + '@50890104b60a4ad58b9ec7504028c606';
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
