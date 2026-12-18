// 自动生成：UNO R3 簇内走线重建 P3（主控晶振排针）
// 删旧导线 → 重建保留单引脚桩线 → 按计划创建簇内连接走线 → save
const PAGE_UUID = '602cb164be67eaef';
const PAGE_NAME = '主控晶振排针';
const KEPT = [{"net": "D3", "segs": [[500, 675, 560, 675]]}, {"net": "D4", "segs": [[500, 665, 560, 665]]}, {"net": "XTAL1", "segs": [[500, 615, 560, 615]]}, {"net": "XTAL2", "segs": [[500, 605, 560, 605]]}, {"net": "D5", "segs": [[500, 595, 560, 595]]}, {"net": "D6", "segs": [[500, 585, 560, 585]]}, {"net": "D7", "segs": [[500, 575, 560, 575]]}, {"net": "D8", "segs": [[500, 565, 560, 565]]}, {"net": "D9", "segs": [[500, 555, 560, 555]]}, {"net": "D10", "segs": [[500, 545, 560, 545]]}, {"net": "D11", "segs": [[500, 535, 560, 535]]}, {"net": "D12", "segs": [[500, 525, 560, 525]]}, {"net": "D13", "segs": [[960, 525, 900, 525]]}, {"net": "A0", "segs": [[960, 585, 900, 585]]}, {"net": "A1", "segs": [[960, 595, 900, 595]]}, {"net": "A2", "segs": [[960, 605, 900, 605]]}, {"net": "A3", "segs": [[960, 615, 900, 615]]}, {"net": "A4", "segs": [[960, 625, 900, 625]]}, {"net": "A5", "segs": [[960, 635, 900, 635]]}, {"net": "RESET", "segs": [[960, 645, 900, 645]]}, {"net": "D0", "segs": [[960, 655, 900, 655]]}, {"net": "D1", "segs": [[960, 665, 900, 665]]}, {"net": "D2", "segs": [[960, 675, 900, 675]]}, {"net": "+3V3", "segs": [[370, 235, 430, 235]]}, {"net": "VIN", "segs": [[370, 195, 430, 195]]}, {"net": "D0", "segs": [[600, 265, 660, 265]]}, {"net": "D1", "segs": [[600, 255, 660, 255]]}, {"net": "D2", "segs": [[600, 245, 660, 245]]}, {"net": "D3", "segs": [[600, 235, 660, 235]]}, {"net": "D4", "segs": [[600, 225, 660, 225]]}, {"net": "D5", "segs": [[600, 215, 660, 215]]}, {"net": "D6", "segs": [[600, 205, 660, 205]]}, {"net": "D7", "segs": [[600, 195, 660, 195]]}, {"net": "A0", "segs": [[480, 255, 540, 255]]}, {"net": "A1", "segs": [[480, 245, 540, 245]]}, {"net": "A2", "segs": [[480, 235, 540, 235]]}, {"net": "A3", "segs": [[480, 225, 540, 225]]}, {"net": "D8", "segs": [[710, 275, 770, 275]]}, {"net": "D9", "segs": [[710, 265, 770, 265]]}, {"net": "D10", "segs": [[710, 255, 770, 255]]}, {"net": "AREF", "segs": [[710, 205, 770, 205]]}];
const ROUTES = [{"net": "GND", "segs": [[165.0, 500.0, 195.0, 500.0], [195.0, 500.0, 195.0, 640.0], [195.0, 640.0, 165.0, 640.0]], "seed": true}, {"net": "XTAL1", "segs": [[135.0, 640.0, 125.0, 640.0], [125.0, 640.0, 125.0, 570.0], [125.0, 570.0, 130.0, 570.0]], "seed": true}, {"net": "XTAL2", "segs": [[135.0, 500.0, 130.0, 500.0], [130.0, 500.0, 130.0, 540.0], [130.0, 540.0, 175.0, 540.0], [175.0, 540.0, 175.0, 570.0], [175.0, 570.0, 170.0, 570.0]], "seed": true}, {"net": "+5V", "segs": [[900.0, 460.0, 775.0, 460.0], [775.0, 460.0, 775.0, 435.0], [775.0, 435.0, 705.0, 435.0], [705.0, 435.0, 705.0, 460.0], [705.0, 460.0, 710.0, 460.0]], "seed": true}, {"net": "+5V", "segs": [[900.0, 535.0, 965.0, 535.0], [965.0, 535.0, 965.0, 490.0], [965.0, 490.0, 895.0, 490.0], [895.0, 490.0, 895.0, 460.0]], "seed": false}, {"net": "+5V", "segs": [[560.0, 625.0, 490.0, 625.0], [490.0, 625.0, 490.0, 490.0], [490.0, 490.0, 705.0, 490.0], [705.0, 490.0, 705.0, 460.0]], "seed": false}, {"net": "+5V", "segs": [[560.0, 645.0, 535.0, 645.0], [535.0, 645.0, 535.0, 625.0]], "seed": false}, {"net": "AREF", "segs": [[900.0, 555.0, 970.0, 555.0], [970.0, 555.0, 970.0, 425.0], [970.0, 425.0, 515.0, 425.0], [515.0, 425.0, 515.0, 460.0], [515.0, 460.0, 520.0, 460.0]], "seed": true}, {"net": "GND", "segs": [[560.0, 635.0, 480.0, 635.0], [480.0, 635.0, 480.0, 485.0], [480.0, 485.0, 565.0, 485.0], [565.0, 485.0, 565.0, 460.0], [565.0, 460.0, 560.0, 460.0]], "seed": true}, {"net": "GND", "segs": [[560.0, 655.0, 530.0, 655.0], [530.0, 655.0, 530.0, 635.0]], "seed": false}, {"net": "GND", "segs": [[750.0, 460.0, 755.0, 460.0], [755.0, 460.0, 755.0, 485.0], [755.0, 485.0, 565.0, 485.0]], "seed": false}, {"net": "GND", "segs": [[940.0, 460.0, 945.0, 460.0], [945.0, 460.0, 945.0, 485.0], [945.0, 485.0, 760.0, 485.0], [760.0, 485.0, 760.0, 480.0], [760.0, 480.0, 755.0, 480.0]], "seed": false}, {"net": "GND", "segs": [[900.0, 565.0, 980.0, 565.0], [980.0, 565.0, 980.0, 480.0], [980.0, 480.0, 945.0, 480.0]], "seed": false}, {"net": "+5V", "segs": [[430.0, 225.0, 365.0, 225.0], [365.0, 225.0, 365.0, 255.0], [365.0, 255.0, 430.0, 255.0]], "seed": true}, {"net": "+5V", "segs": [[600.0, 110.0, 605.0, 110.0], [605.0, 110.0, 605.0, 160.0], [605.0, 160.0, 365.0, 160.0], [365.0, 160.0, 365.0, 225.0]], "seed": false}, {"net": "A4", "segs": [[770.0, 195.0, 745.0, 195.0], [745.0, 195.0, 745.0, 165.0], [745.0, 165.0, 515.0, 165.0], [515.0, 165.0, 515.0, 215.0], [515.0, 215.0, 540.0, 215.0]], "seed": true}, {"net": "A5", "segs": [[770.0, 185.0, 755.0, 185.0], [755.0, 185.0, 755.0, 155.0], [755.0, 155.0, 615.0, 155.0], [615.0, 155.0, 615.0, 175.0], [615.0, 175.0, 535.0, 175.0], [535.0, 175.0, 535.0, 205.0], [535.0, 205.0, 540.0, 205.0]], "seed": true}, {"net": "D11", "segs": [[600.0, 100.0, 705.0, 100.0], [705.0, 100.0, 705.0, 245.0], [705.0, 245.0, 770.0, 245.0]], "seed": true}, {"net": "D12", "segs": [[560.0, 110.0, 555.0, 110.0], [555.0, 110.0, 555.0, 145.0], [555.0, 145.0, 700.0, 145.0], [700.0, 145.0, 700.0, 235.0], [700.0, 235.0, 770.0, 235.0]], "seed": true}, {"net": "D13", "segs": [[560.0, 100.0, 535.0, 100.0], [535.0, 100.0, 535.0, 60.0], [535.0, 60.0, 715.0, 60.0], [715.0, 60.0, 715.0, 225.0], [715.0, 225.0, 770.0, 225.0]], "seed": true}, {"net": "GND", "segs": [[430.0, 205.0, 425.0, 205.0], [425.0, 205.0, 425.0, 215.0], [425.0, 215.0, 430.0, 215.0]], "seed": true}, {"net": "GND", "segs": [[600.0, 90.0, 605.0, 90.0], [605.0, 90.0, 605.0, 50.0], [605.0, 50.0, 385.0, 50.0], [385.0, 50.0, 385.0, 205.0], [385.0, 205.0, 425.0, 205.0]], "seed": false}, {"net": "GND", "segs": [[770.0, 215.0, 720.0, 215.0], [720.0, 215.0, 720.0, 90.0], [720.0, 90.0, 605.0, 90.0]], "seed": false}, {"net": "RESET", "segs": [[560.0, 90.0, 355.0, 90.0], [355.0, 90.0, 355.0, 245.0], [355.0, 245.0, 430.0, 245.0]], "seed": true}];
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const out = { tag: 'P3', created: 0, keptCreated: 0, keptErr: [], routeErr: [], steps: [] };
try {
  const TAB = PAGE_UUID + '@50890104b60a4ad58b9ec7504028c606';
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
