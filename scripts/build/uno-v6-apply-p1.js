// 自动生成：UNO R3 布局 v6（按核心引脚朝向摆放）+ 簇内走线 route-v6，整页重建 P1（USB输入与串口）
// 删除旧线 → 移动/旋转器件 → 重建 kept 桩线 → 建 routed 走线 → DRC → save
const PAGE_UUID = '1ea7c759aced6d86';
const PAGE_NAME = 'USB输入与串口';
const MOVES = [{"id": "280e05fd932d6c8c", "ref": "J1", "x": 360, "y": 380, "rot": 0}, {"id": "1d273715423c50cf", "ref": "R1", "x": 200, "y": 480, "rot": 180}, {"id": "d84e9c782df9da41", "ref": "R2", "x": 200, "y": 420, "rot": 180}, {"id": "1b1a6c83e4aa5e08", "ref": "R3", "x": 200, "y": 350, "rot": 180}, {"id": "9cb81992f3adfcbd", "ref": "R4", "x": 200, "y": 290, "rot": 180}, {"id": "85484087b31870be", "ref": "U2", "x": 860, "y": 380, "rot": 0}, {"id": "88ba925927f98b48", "ref": "C1", "x": 700, "y": 470, "rot": 180}, {"id": "36b1359f3c7c1c69", "ref": "C6", "x": 1000, "y": 420, "rot": 0}];
const KEPT = [{"net": "UD_P", "segs": [[180, 480, 120.0, 480.0]]}, {"net": "UD_N", "segs": [[180, 420, 120.0, 420.0]]}, {"net": "D0", "segs": [[815, 405, 755.0, 405.0]]}, {"net": "D1", "segs": [[815, 395, 755.0, 395.0]]}, {"net": "UD_P", "segs": [[815, 375, 755.0, 375.0]]}, {"net": "UD_N", "segs": [[815, 365, 755.0, 365.0]]}, {"net": "DTR", "segs": [[905, 385, 965.0, 385.0]]}];
const ROUTES = [{"net": "+5V", "segs": [[330.0, 430.0, 305.0, 430.0], [305.0, 430.0, 305.0, 340.0], [305.0, 340.0, 330.0, 340.0]], "seed": true}, {"net": "CC1", "segs": [[220.0, 350.0, 295.0, 350.0], [295.0, 350.0, 295.0, 410.0], [295.0, 410.0, 330.0, 410.0]], "seed": true}, {"net": "CC2", "segs": [[220.0, 290.0, 300.0, 290.0], [300.0, 290.0, 300.0, 350.0], [300.0, 350.0, 330.0, 350.0]], "seed": true}, {"net": "GND", "segs": [[380.0, 310.0, 380.0, 300.0], [380.0, 300.0, 390.0, 300.0], [390.0, 300.0, 390.0, 310.0]], "seed": true}, {"net": "GND", "segs": [[330.0, 330.0, 325.0, 330.0], [325.0, 330.0, 325.0, 300.0], [325.0, 300.0, 380.0, 300.0]], "seed": false}, {"net": "GND", "segs": [[330.0, 440.0, 285.0, 440.0], [285.0, 440.0, 285.0, 330.0], [285.0, 330.0, 325.0, 330.0]], "seed": false}, {"net": "GND", "segs": [[380.0, 460.0, 380.0, 465.0], [380.0, 465.0, 325.0, 465.0], [325.0, 465.0, 325.0, 440.0]], "seed": false}, {"net": "GND", "segs": [[390.0, 460.0, 390.0, 470.0], [390.0, 470.0, 380.0, 470.0], [380.0, 470.0, 380.0, 465.0]], "seed": false}, {"net": "GND", "segs": [[180.0, 350.0, 175.0, 350.0], [175.0, 350.0, 175.0, 370.0], [175.0, 370.0, 285.0, 370.0]], "seed": false}, {"net": "GND", "segs": [[180.0, 290.0, 175.0, 290.0], [175.0, 290.0, 175.0, 350.0]], "seed": false}, {"net": "USB_DN", "segs": [[330.0, 380.0, 300.0, 380.0], [300.0, 380.0, 300.0, 400.0], [300.0, 400.0, 330.0, 400.0]], "seed": true}, {"net": "USB_DN", "segs": [[220.0, 420.0, 300.0, 420.0], [300.0, 420.0, 300.0, 400.0]], "seed": false}, {"net": "USB_DP", "segs": [[330.0, 390.0, 290.0, 390.0], [290.0, 390.0, 290.0, 370.0], [290.0, 370.0, 330.0, 370.0]], "seed": true}, {"net": "USB_DP", "segs": [[220.0, 480.0, 260.0, 480.0], [260.0, 480.0, 260.0, 390.0], [260.0, 390.0, 290.0, 390.0]], "seed": false}, {"net": "+5V", "segs": [[980.0, 420.0, 910.0, 420.0], [910.0, 420.0, 910.0, 415.0], [910.0, 415.0, 905.0, 415.0]], "seed": true}, {"net": "CH_V3", "segs": [[720.0, 470.0, 745.0, 470.0], [745.0, 470.0, 745.0, 385.0], [745.0, 385.0, 815.0, 385.0]], "seed": true}, {"net": "GND", "segs": [[680.0, 470.0, 675.0, 470.0], [675.0, 470.0, 675.0, 415.0], [675.0, 415.0, 815.0, 415.0]], "seed": true}, {"net": "GND", "segs": [[1020.0, 420.0, 1025.0, 420.0], [1025.0, 420.0, 1025.0, 445.0], [1025.0, 445.0, 810.0, 445.0], [810.0, 445.0, 810.0, 415.0]], "seed": false}];
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const out = { tag: 'P1', moved: 0, moveErr: [], created: 0, keptCreated: 0, keptErr: [], routeErr: [], steps: [] };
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
