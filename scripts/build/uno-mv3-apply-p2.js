// 自动生成：UNO R3 多图页布局 v3 P2（电源与复位指示）——扩框占满图页 + 簇居中
// 步骤：删旧导线/旧框 → 平移器件到新簇位置 → 挪簇标题 → 建新框 → 重建桩线 → save
const PAGE_UUID = '0603b73e03590200';
const MOVES = [{"id": "c43d36406083d353", "ref": "U3", "x": 190.0, "y": 460.0}, {"id": "c536c2c9879f7822", "ref": "D1", "x": 180.0, "y": 370.0}, {"id": "e4964c59dd2c8054", "ref": "C7", "x": 180.0, "y": 300.0}, {"id": "a0cb6f2430e5a60f", "ref": "SW1", "x": 500.0, "y": 450.0}, {"id": "3d574f503a8d2f9e", "ref": "R5", "x": 500.0, "y": 380.0}, {"id": "322736b9f4959871", "ref": "C5", "x": 500.0, "y": 310.0}, {"id": "4b0c537525f53a42", "ref": "LED1", "x": 790.0, "y": 510.0}, {"id": "fe1e6f85f1d6abb8", "ref": "R6", "x": 790.0, "y": 430.0}, {"id": "72dca07e82013723", "ref": "LED2", "x": 990.0, "y": 510.0}, {"id": "db0308e21867f071", "ref": "R7", "x": 990.0, "y": 430.0}];
const TEXTS = [{"id": "5c11ca21a9d481ac", "content": "3  5V / 3.3V 电源 · U3", "x": 28.0, "y": 764.0}, {"id": "3218faca1516cfd9", "content": "4  复位电路 · SW1", "x": 388.0, "y": 764.0}, {"id": "9afb77874af52f98", "content": "5  状态指示 · LED", "x": 648.0, "y": 764.0}];
const DEL_RECTS = ["8c293372f5ebc966", "3278820a7b3044fd", "2a1e830333a79161"];
const NEW_RECTS = [{"x": 20.0, "y": 760.0, "w": 330.0, "h": 740.0}, {"x": 380.0, "y": 760.0, "w": 230.0, "h": 740.0}, {"x": 640.0, "y": 760.0, "w": 510.0, "h": 580.0}];
const STUBS = [["U3", "1", "GND", 130.0, 470.0, 70.0, 470.0], ["U3", "3", "+5V", 130.0, 450.0, 70.0, 450.0], ["U3", "2", "+3V3", 130.0, 460.0, 70.0, 460.0], ["U3", "4", "+3V3", 240.0, 460.0, 300.0, 460.0], ["D1", "2", "+5V", 200.0, 370.0, 260.0, 370.0], ["D1", "1", "VIN", 160.0, 370.0, 100.0, 370.0], ["C7", "2", "GND", 200.0, 300.0, 260.0, 300.0], ["C7", "1", "+3V3", 160.0, 300.0, 100.0, 300.0], ["SW1", "4", "GND", 520.0, 430.0, 580.0, 430.0], ["SW1", "3", "GND", 480.0, 430.0, 420.0, 430.0], ["SW1", "1", "RESET", 480.0, 460.0, 420.0, 460.0], ["SW1", "2", "RESET", 520.0, 460.0, 580.0, 460.0], ["R5", "2", "+5V", 520.0, 380.0, 580.0, 380.0], ["R5", "1", "RESET", 480.0, 380.0, 420.0, 380.0], ["C5", "2", "RESET", 520.0, 310.0, 580.0, 310.0], ["C5", "1", "DTR", 480.0, 310.0, 420.0, 310.0], ["LED1", "1", "GND", 770.0, 510.0, 710.0, 510.0], ["LED1", "2", "PWR_LED", 810.0, 510.0, 870.0, 510.0], ["R6", "1", "+5V", 770.0, 430.0, 710.0, 430.0], ["R6", "2", "PWR_LED", 810.0, 430.0, 870.0, 430.0], ["LED2", "2", "GND", 1010.0, 505.0, 1070.0, 505.0], ["LED2", "1", "D13_LED", 970.0, 505.0, 910.0, 505.0], ["R7", "2", "D13_LED", 1010.0, 430.0, 1070.0, 430.0], ["R7", "1", "D13", 970.0, 430.0, 910.0, 430.0]];
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const out = { tag: 'P2', steps: [] };
try {
  const op = await eda.dmt_EditorControl.openDocument(PAGE_UUID).catch((e) => 'ERR ' + String(e).slice(0, 80));
  const rd = await eda.dmt_EditorControl.waitForDocumentReady(PAGE_UUID, 20000).catch((e) => 'ERR ' + String(e).slice(0, 80));
  await sleep(1200);
  const cur = await eda.dmt_Schematic.getCurrentSchematicPageInfo();
  out.page = cur && cur.name; out.open = op; out.ready = rd;
  // 1) 删旧导线（标签随线删除）
  const ws = (await eda.sch_PrimitiveWire.getAll()) || [];
  const wids = ws.map((w) => w.primitiveId);
  out.wireIds = wids.length;
  if (wids.length) out.wireDel = await eda.sch_PrimitiveWire.delete(wids).catch((e) => 'ERR ' + String(e).slice(0, 80));
  await sleep(900);
  out.wiresAfterDel = ((await eda.sch_PrimitiveWire.getAll()) || []).length;
  // 2) 删旧框
  out.rectDel = await eda.sch_PrimitiveRectangle.delete(DEL_RECTS).catch((e) => 'ERR ' + String(e).slice(0, 80));
  await sleep(500);
  out.rectsAfterDel = ((await eda.sch_PrimitiveRectangle.getAll()) || []).length;
  // 3) 移动器件（整簇平移到新框中心）
  out.moved = 0; out.moveErr = [];
  for (let i = 0; i < MOVES.length; i++) {
    const m = MOVES[i];
    try {
      const r = await eda.sch_PrimitiveComponent.modify(m.id, { x: m.x, y: m.y });
      if (r) out.moved++; else out.moveErr.push([m.ref, String(r).slice(0, 60)]);
    } catch (e) { out.moveErr.push([m.ref, String(e).slice(0, 80)]); }
    if (i % 4 === 3) await sleep(120);
  }
  await sleep(800);
  // 4) 挪簇标题（贴新框上边）
  out.textMod = 0; out.textErr = [];
  for (const t of TEXTS) {
    try {
      const r = await eda.sch_PrimitiveText.modify(t.id, { x: t.x, y: t.y, content: t.content });
      if (r) out.textMod++; else out.textErr.push([t.content, String(r).slice(0, 60)]);
    } catch (e) { out.textErr.push([t.content, String(e).slice(0, 80)]); }
    await sleep(150);
  }
  // 5) 建新框
  out.rects = 0; out.rectErr = [];
  for (const r of NEW_RECTS) {
    try {
      const ret = await eda.sch_PrimitiveRectangle.create(r.x, r.y, r.w, r.h, 6, 0, '#FFA500', 'none', 2, null, null);
      if (ret) out.rects++;
    } catch (e) { out.rectErr.push(String(e).slice(0, 100)); }
    await sleep(180);
  }
  // 6) 重建桩线
  out.created = 0; out.stubErr = [];
  for (let i = 0; i < STUBS.length; i++) {
    const [ref, pin, net, x1, y1, x2, y2] = STUBS[i];
    try {
      const w = await eda.sch_PrimitiveWire.create([[x1, y1, x2, y2]], net);
      if (w && w.primitiveId) out.created++;
      else out.stubErr.push([ref, pin, net, 'ret']);
    } catch (e) { out.stubErr.push([ref, pin, net, String(e).slice(0, 100)]); }
    if (i % 15 === 14) await sleep(120);
  }
  await sleep(1500);
  out.wiresAfter = ((await eda.sch_PrimitiveWire.getAll()) || []).length;
  out.rectsAfter = ((await eda.sch_PrimitiveRectangle.getAll()) || []).length;
  out.textsAfter = ((await eda.sch_PrimitiveText.getAll()) || []).length;
  out.compsAfter = ((await eda.sch_PrimitiveComponent.getAll()) || []).length;
  const drc = await eda.sch_Drc.check(true, false, true).catch((e) => 'ERR ' + String(e).slice(0, 80));
  out.drcN = Array.isArray(drc) ? drc.length : String(drc).slice(0, 80);
  out.drcHead = Array.isArray(drc) ? drc.slice(0, 8).map((e) => e.type + ':' + (e.rule || '')) : [];
  out.save = await eda.sch_Document.save().catch((e) => 'ERR ' + String(e).slice(0, 80));
} catch (e) { out.err = String((e && e.stack) || e).slice(0, 400); }
return out;
