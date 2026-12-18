// 自动生成：UNO R3 布局 v6（按核心引脚朝向摆放）+ 簇内走线 route-v6，整页重建 P3（主控晶振排针）
// 删除旧线 → 移动/旋转器件 → 重建 kept 桩线 → 建 routed 走线 → DRC → save
const PAGE_UUID = '602cb164be67eaef';
const PAGE_NAME = '主控晶振排针';
const MOVES = [{"id": "a4bda0ea62bf3cac", "ref": "C3", "x": 90, "y": 570, "rot": 180}, {"id": "087f55e6a1e84b88", "ref": "Y1", "x": 150, "y": 570, "rot": 0}, {"id": "32e46a299efc3292", "ref": "C4", "x": 210, "y": 570, "rot": 0}, {"id": "c3f2f9f4fd524674", "ref": "U1", "x": 730, "y": 580, "rot": 0}, {"id": "c418c2a936ae817b", "ref": "C8", "x": 450, "y": 630, "rot": 180}, {"id": "fed685fcb9abe34a", "ref": "C2", "x": 1020, "y": 550, "rot": 0}, {"id": "a4725e7c7747b68c", "ref": "C9", "x": 1020, "y": 480, "rot": 0}, {"id": "c6d258deefa80a87", "ref": "J2", "x": 450, "y": 230, "rot": 0}, {"id": "3cd31184fec82fcb", "ref": "J3", "x": 560, "y": 230, "rot": 0}, {"id": "7484c1d08db25070", "ref": "J4", "x": 680, "y": 230, "rot": 0}, {"id": "c96211969b900e5e", "ref": "J5", "x": 790, "y": 230, "rot": 0}, {"id": "df19e2f07471ae29", "ref": "J6", "x": 580, "y": 100, "rot": 0}];
const KEPT = [{"net": "D3", "segs": [[560, 655, 500.0, 655.0]]}, {"net": "D4", "segs": [[560, 645, 500.0, 645.0]]}, {"net": "XTAL1", "segs": [[560, 595, 500.0, 595.0]]}, {"net": "XTAL2", "segs": [[560, 585, 500.0, 585.0]]}, {"net": "D5", "segs": [[560, 575, 500.0, 575.0]]}, {"net": "D6", "segs": [[560, 565, 500.0, 565.0]]}, {"net": "D7", "segs": [[560, 555, 500.0, 555.0]]}, {"net": "D8", "segs": [[560, 545, 500.0, 545.0]]}, {"net": "D9", "segs": [[560, 535, 500.0, 535.0]]}, {"net": "D10", "segs": [[560, 525, 500.0, 525.0]]}, {"net": "D11", "segs": [[560, 515, 500.0, 515.0]]}, {"net": "D12", "segs": [[560, 505, 500.0, 505.0]]}, {"net": "D13", "segs": [[900, 505, 960.0, 505.0]]}, {"net": "A0", "segs": [[900, 565, 960.0, 565.0]]}, {"net": "A1", "segs": [[900, 575, 960.0, 575.0]]}, {"net": "A2", "segs": [[900, 585, 960.0, 585.0]]}, {"net": "A3", "segs": [[900, 595, 960.0, 595.0]]}, {"net": "A4", "segs": [[900, 605, 960.0, 605.0]]}, {"net": "A5", "segs": [[900, 615, 960.0, 615.0]]}, {"net": "RESET", "segs": [[900, 625, 960.0, 625.0]]}, {"net": "D0", "segs": [[900, 635, 960.0, 635.0]]}, {"net": "D1", "segs": [[900, 645, 960.0, 645.0]]}, {"net": "D2", "segs": [[900, 655, 960.0, 655.0]]}, {"net": "+3V3", "segs": [[430, 235, 370.0, 235.0]]}, {"net": "VIN", "segs": [[430, 195, 370.0, 195.0]]}, {"net": "A0", "segs": [[540, 255, 480.0, 255.0]]}, {"net": "A1", "segs": [[540, 245, 480.0, 245.0]]}, {"net": "A2", "segs": [[540, 235, 480.0, 235.0]]}, {"net": "A3", "segs": [[540, 225, 480.0, 225.0]]}, {"net": "D0", "segs": [[660, 265, 600.0, 265.0]]}, {"net": "D1", "segs": [[660, 255, 600.0, 255.0]]}, {"net": "D2", "segs": [[660, 245, 600.0, 245.0]]}, {"net": "D3", "segs": [[660, 235, 600.0, 235.0]]}, {"net": "D4", "segs": [[660, 225, 600.0, 225.0]]}, {"net": "D5", "segs": [[660, 215, 600.0, 215.0]]}, {"net": "D6", "segs": [[660, 205, 600.0, 205.0]]}, {"net": "D7", "segs": [[660, 195, 600.0, 195.0]]}, {"net": "D8", "segs": [[770, 275, 710.0, 275.0]]}, {"net": "D9", "segs": [[770, 265, 710.0, 265.0]]}, {"net": "D10", "segs": [[770, 255, 710.0, 255.0]]}, {"net": "AREF", "segs": [[770, 205, 710.0, 205.0]]}];
const ROUTES = [{"net": "GND", "segs": [[225.0, 570.0, 230.0, 570.0], [230.0, 570.0, 230.0, 595.0], [230.0, 595.0, 70.0, 595.0], [70.0, 595.0, 70.0, 570.0], [70.0, 570.0, 75.0, 570.0]], "seed": true}, {"net": "XTAL1", "segs": [[130.0, 570.0, 105.0, 570.0]], "seed": true}, {"net": "XTAL2", "segs": [[195.0, 570.0, 170.0, 570.0]], "seed": true}, {"net": "+5V", "segs": [[560.0, 605.0, 535.0, 605.0], [535.0, 605.0, 535.0, 625.0], [535.0, 625.0, 560.0, 625.0]], "seed": true}, {"net": "+5V", "segs": [[470.0, 630.0, 535.0, 630.0], [535.0, 630.0, 535.0, 625.0]], "seed": false}, {"net": "+5V", "segs": [[900.0, 515.0, 965.0, 515.0], [965.0, 515.0, 965.0, 475.0], [965.0, 475.0, 490.0, 475.0], [490.0, 475.0, 490.0, 630.0]], "seed": false}, {"net": "+5V", "segs": [[1000.0, 480.0, 965.0, 480.0]], "seed": false}, {"net": "AREF", "segs": [[1000.0, 550.0, 925.0, 550.0], [925.0, 550.0, 925.0, 535.0], [925.0, 535.0, 900.0, 535.0]], "seed": true}, {"net": "GND", "segs": [[560.0, 615.0, 530.0, 615.0], [530.0, 615.0, 530.0, 635.0], [530.0, 635.0, 560.0, 635.0]], "seed": true}, {"net": "GND", "segs": [[430.0, 630.0, 425.0, 630.0], [425.0, 630.0, 425.0, 655.0], [425.0, 655.0, 490.0, 655.0], [490.0, 655.0, 490.0, 635.0], [490.0, 635.0, 530.0, 635.0]], "seed": false}, {"net": "GND", "segs": [[900.0, 545.0, 915.0, 545.0], [915.0, 545.0, 915.0, 555.0], [915.0, 555.0, 965.0, 555.0], [965.0, 555.0, 965.0, 680.0], [965.0, 680.0, 485.0, 680.0], [485.0, 680.0, 485.0, 655.0]], "seed": false}, {"net": "GND", "segs": [[1040.0, 550.0, 1045.0, 550.0], [1045.0, 550.0, 1045.0, 575.0], [1045.0, 575.0, 965.0, 575.0]], "seed": false}, {"net": "GND", "segs": [[1040.0, 480.0, 1045.0, 480.0], [1045.0, 480.0, 1045.0, 550.0]], "seed": false}, {"net": "+5V", "segs": [[430.0, 225.0, 365.0, 225.0], [365.0, 225.0, 365.0, 255.0], [365.0, 255.0, 430.0, 255.0]], "seed": true}, {"net": "+5V", "segs": [[600.0, 110.0, 605.0, 110.0], [605.0, 110.0, 605.0, 165.0], [605.0, 165.0, 365.0, 165.0], [365.0, 165.0, 365.0, 225.0]], "seed": false}, {"net": "A4", "segs": [[770.0, 195.0, 745.0, 195.0], [745.0, 195.0, 745.0, 170.0], [745.0, 170.0, 515.0, 170.0], [515.0, 170.0, 515.0, 215.0], [515.0, 215.0, 540.0, 215.0]], "seed": true}, {"net": "A5", "segs": [[770.0, 185.0, 755.0, 185.0], [755.0, 185.0, 755.0, 160.0], [755.0, 160.0, 615.0, 160.0], [615.0, 160.0, 615.0, 180.0], [615.0, 180.0, 535.0, 180.0], [535.0, 180.0, 535.0, 205.0], [535.0, 205.0, 540.0, 205.0]], "seed": true}, {"net": "D11", "segs": [[600.0, 100.0, 740.0, 100.0], [740.0, 100.0, 740.0, 190.0], [740.0, 190.0, 705.0, 190.0], [705.0, 190.0, 705.0, 245.0], [705.0, 245.0, 770.0, 245.0]], "seed": true}, {"net": "D12", "segs": [[560.0, 110.0, 510.0, 110.0], [510.0, 110.0, 510.0, 195.0], [510.0, 195.0, 475.0, 195.0], [475.0, 195.0, 475.0, 290.0], [475.0, 290.0, 700.0, 290.0], [700.0, 290.0, 700.0, 235.0], [700.0, 235.0, 770.0, 235.0]], "seed": true}, {"net": "D13", "segs": [[560.0, 100.0, 355.0, 100.0], [355.0, 100.0, 355.0, 300.0], [355.0, 300.0, 705.0, 300.0], [705.0, 300.0, 705.0, 250.0], [705.0, 250.0, 715.0, 250.0], [715.0, 250.0, 715.0, 225.0], [715.0, 225.0, 770.0, 225.0]], "seed": true}, {"net": "GND", "segs": [[430.0, 205.0, 425.0, 205.0], [425.0, 205.0, 425.0, 215.0], [425.0, 215.0, 430.0, 215.0]], "seed": true}, {"net": "GND", "segs": [[600.0, 90.0, 625.0, 90.0], [625.0, 90.0, 625.0, 150.0], [625.0, 150.0, 385.0, 150.0], [385.0, 150.0, 385.0, 205.0], [385.0, 205.0, 425.0, 205.0]], "seed": false}, {"net": "GND", "segs": [[770.0, 215.0, 725.0, 215.0], [725.0, 215.0, 725.0, 300.0], [725.0, 300.0, 850.0, 300.0], [850.0, 300.0, 850.0, 145.0], [850.0, 145.0, 625.0, 145.0]], "seed": false}, {"net": "RESET", "segs": [[560.0, 90.0, 345.0, 90.0], [345.0, 90.0, 345.0, 245.0], [345.0, 245.0, 430.0, 245.0]], "seed": true}];
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const out = { tag: 'P3', moved: 0, moveErr: [], created: 0, keptCreated: 0, keptErr: [], routeErr: [], steps: [] };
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
