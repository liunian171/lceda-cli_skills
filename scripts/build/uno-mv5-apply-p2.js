// 自动生成：UNO R3 多图页布局 v5 P2（电源与复位指示）——明细表已隐藏/并入 P4 + 框铺满整页 + 簇居中
// 步骤：删旧导线/旧框 → 平移器件到新簇位置 → 挪簇标题 → 建新框 → 重建桩线 → save
const PAGE_UUID = '0603b73e03590200';
const MOVES = [{"id": "c43d36406083d353", "ref": "U3", "x": 160.0, "y": 460.0}, {"id": "c536c2c9879f7822", "ref": "D1", "x": 150.0, "y": 370.0}, {"id": "e4964c59dd2c8054", "ref": "C7", "x": 150.0, "y": 300.0}, {"id": "a0cb6f2430e5a60f", "ref": "SW1", "x": 440.0, "y": 450.0}, {"id": "3d574f503a8d2f9e", "ref": "R5", "x": 440.0, "y": 380.0}, {"id": "322736b9f4959871", "ref": "C5", "x": 440.0, "y": 310.0}, {"id": "4b0c537525f53a42", "ref": "LED1", "x": 770.0, "y": 430.0}, {"id": "fe1e6f85f1d6abb8", "ref": "R6", "x": 770.0, "y": 350.0}, {"id": "72dca07e82013723", "ref": "LED2", "x": 970.0, "y": 430.0}, {"id": "db0308e21867f071", "ref": "R7", "x": 970.0, "y": 350.0}];
const TEXTS = [{"id": "5c11ca21a9d481ac", "content": "3  5V / 3.3V 电源 · U3", "x": 28.0, "y": 764.0}, {"id": "3218faca1516cfd9", "content": "4  复位电路 · SW1", "x": 338.0, "y": 764.0}, {"id": "9afb77874af52f98", "content": "5  状态指示 · LED", "x": 588.0, "y": 764.0}];
const DEL_RECTS = ["63437017b40719fd", "d8300da4a3ae5684", "df545eaef049d803"];
const NEW_RECTS = [{"x": 20.0, "y": 760.0, "w": 280.0, "h": 740.0}, {"x": 330.0, "y": 760.0, "w": 220.0, "h": 740.0}, {"x": 580.0, "y": 760.0, "w": 570.0, "h": 740.0}];
const STUBS = [["U3", "1", "GND", 100.0, 470.0, 40.0, 470.0], ["U3", "3", "+5V", 100.0, 450.0, 40.0, 450.0], ["U3", "2", "+3V3", 100.0, 460.0, 40.0, 460.0], ["U3", "4", "+3V3", 210.0, 460.0, 270.0, 460.0], ["D1", "2", "+5V", 170.0, 370.0, 230.0, 370.0], ["D1", "1", "VIN", 130.0, 370.0, 70.0, 370.0], ["C7", "2", "GND", 170.0, 300.0, 230.0, 300.0], ["C7", "1", "+3V3", 130.0, 300.0, 70.0, 300.0], ["SW1", "4", "GND", 460.0, 430.0, 520.0, 430.0], ["SW1", "3", "GND", 420.0, 430.0, 360.0, 430.0], ["SW1", "1", "RESET", 420.0, 460.0, 360.0, 460.0], ["SW1", "2", "RESET", 460.0, 460.0, 520.0, 460.0], ["R5", "2", "+5V", 460.0, 380.0, 520.0, 380.0], ["R5", "1", "RESET", 420.0, 380.0, 360.0, 380.0], ["C5", "2", "RESET", 460.0, 310.0, 520.0, 310.0], ["C5", "1", "DTR", 420.0, 310.0, 360.0, 310.0], ["LED1", "1", "GND", 750.0, 430.0, 690.0, 430.0], ["LED1", "2", "PWR_LED", 790.0, 430.0, 850.0, 430.0], ["R6", "1", "+5V", 750.0, 350.0, 690.0, 350.0], ["R6", "2", "PWR_LED", 790.0, 350.0, 850.0, 350.0], ["LED2", "2", "GND", 990.0, 425.0, 1050.0, 425.0], ["LED2", "1", "D13_LED", 950.0, 425.0, 890.0, 425.0], ["R7", "2", "D13_LED", 990.0, 350.0, 1050.0, 350.0], ["R7", "1", "D13", 950.0, 350.0, 890.0, 350.0]];
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const out = { tag: 'P2', steps: [] };
try {
  const TAB = PAGE_UUID + '@50890104b60a4ad58b9ec7504028c606';
  const op = await eda.dmt_EditorControl.openDocument(PAGE_UUID).catch((e) => 'ERR ' + String(e).slice(0, 80));
  const rd = await eda.dmt_EditorControl.waitForDocumentReady(TAB, 20000).catch((e) => 'ERR ' + String(e).slice(0, 80));
  out.act = await eda.dmt_EditorControl.activateDocument(TAB).catch((e) => 'ERR ' + String(e).slice(0, 80));
  await sleep(1000);
  const cur = await eda.dmt_Schematic.getCurrentSchematicPageInfo();
  out.page = cur && cur.name; out.curUuid = cur && cur.uuid; out.open = op; out.ready = rd;
  if (!cur || cur.uuid !== PAGE_UUID) throw new Error('NOT_ACTIVE_PAGE:' + (cur && cur.name));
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
