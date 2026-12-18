// 自动生成：UNO R3 多图页布局 v5 P3（主控晶振排针）——明细表已隐藏/并入 P4 + 框铺满整页 + 簇居中
// 步骤：删旧导线/旧框 → 平移器件到新簇位置 → 挪簇标题 → 建新框 → 重建桩线 → save
const PAGE_UUID = '602cb164be67eaef';
const MOVES = [{"id": "a4bda0ea62bf3cac", "ref": "C3", "x": 150.0, "y": 640.0}, {"id": "087f55e6a1e84b88", "ref": "Y1", "x": 150.0, "y": 570.0}, {"id": "32e46a299efc3292", "ref": "C4", "x": 150.0, "y": 500.0}, {"id": "c3f2f9f4fd524674", "ref": "U1", "x": 730.0, "y": 600.0}, {"id": "fed685fcb9abe34a", "ref": "C2", "x": 540.0, "y": 460.0}, {"id": "c418c2a936ae817b", "ref": "C8", "x": 730.0, "y": 460.0}, {"id": "a4725e7c7747b68c", "ref": "C9", "x": 920.0, "y": 460.0}, {"id": "c6d258deefa80a87", "ref": "J2", "x": 450.0, "y": 230.0}, {"id": "3cd31184fec82fcb", "ref": "J3", "x": 560.0, "y": 230.0}, {"id": "7484c1d08db25070", "ref": "J4", "x": 680.0, "y": 230.0}, {"id": "c96211969b900e5e", "ref": "J5", "x": 790.0, "y": 230.0}, {"id": "df19e2f07471ae29", "ref": "J6", "x": 580.0, "y": 100.0}];
const TEXTS = [{"id": "cee44b9f380ab02a", "content": "6  16MHz 晶振 Y1", "x": 28.0, "y": 764.0}, {"id": "7ac8fb1b4f1613d9", "content": "7  ATmega328P-AU 主控 U1", "x": 308.0, "y": 764.0}, {"id": "b92fa23745af07f0", "content": "8  UNO R3 排针 · J2-J6", "x": 28.0, "y": 354.0}];
const DEL_RECTS = ["fc4c54ac516e82d8", "dc9ff8d0ce3ecdbe", "8c4f135d157e1304"];
const NEW_RECTS = [{"x": 20.0, "y": 760.0, "w": 250.0, "h": 380.0}, {"x": 300.0, "y": 760.0, "w": 850.0, "h": 380.0}, {"x": 20.0, "y": 350.0, "w": 1130.0, "h": 330.0}];
const STUBS = [["C3", "2", "GND", 165.0, 640.0, 225.0, 640.0], ["C3", "1", "XTAL1", 135.0, 640.0, 75.0, 640.0], ["Y1", "1", "XTAL1", 130.0, 570.0, 70.0, 570.0], ["Y1", "2", "XTAL2", 170.0, 570.0, 230.0, 570.0], ["C4", "2", "GND", 165.0, 500.0, 225.0, 500.0], ["C4", "1", "XTAL2", 135.0, 500.0, 75.0, 500.0], ["U1", "3", "GND", 560.0, 655.0, 500.0, 655.0], ["U1", "5", "GND", 560.0, 635.0, 500.0, 635.0], ["U1", "21", "GND", 900.0, 565.0, 960.0, 565.0], ["U1", "4", "+5V", 560.0, 645.0, 500.0, 645.0], ["U1", "6", "+5V", 560.0, 625.0, 500.0, 625.0], ["U1", "18", "+5V", 900.0, 535.0, 960.0, 535.0], ["U1", "29", "RESET", 900.0, 645.0, 960.0, 645.0], ["U1", "20", "AREF", 900.0, 555.0, 960.0, 555.0], ["U1", "7", "XTAL1", 560.0, 615.0, 500.0, 615.0], ["U1", "8", "XTAL2", 560.0, 605.0, 500.0, 605.0], ["U1", "30", "D0", 900.0, 655.0, 960.0, 655.0], ["U1", "31", "D1", 900.0, 665.0, 960.0, 665.0], ["U1", "32", "D2", 900.0, 675.0, 960.0, 675.0], ["U1", "1", "D3", 560.0, 675.0, 500.0, 675.0], ["U1", "2", "D4", 560.0, 665.0, 500.0, 665.0], ["U1", "9", "D5", 560.0, 595.0, 500.0, 595.0], ["U1", "10", "D6", 560.0, 585.0, 500.0, 585.0], ["U1", "11", "D7", 560.0, 575.0, 500.0, 575.0], ["U1", "12", "D8", 560.0, 565.0, 500.0, 565.0], ["U1", "13", "D9", 560.0, 555.0, 500.0, 555.0], ["U1", "14", "D10", 560.0, 545.0, 500.0, 545.0], ["U1", "15", "D11", 560.0, 535.0, 500.0, 535.0], ["U1", "16", "D12", 560.0, 525.0, 500.0, 525.0], ["U1", "17", "D13", 900.0, 525.0, 960.0, 525.0], ["U1", "23", "A0", 900.0, 585.0, 960.0, 585.0], ["U1", "24", "A1", 900.0, 595.0, 960.0, 595.0], ["U1", "25", "A2", 900.0, 605.0, 960.0, 605.0], ["U1", "26", "A3", 900.0, 615.0, 960.0, 615.0], ["U1", "27", "A4", 900.0, 625.0, 960.0, 625.0], ["U1", "28", "A5", 900.0, 635.0, 960.0, 635.0], ["C2", "2", "GND", 560.0, 460.0, 620.0, 460.0], ["C2", "1", "AREF", 520.0, 460.0, 460.0, 460.0], ["C8", "2", "GND", 750.0, 460.0, 810.0, 460.0], ["C8", "1", "+5V", 710.0, 460.0, 650.0, 460.0], ["C9", "2", "GND", 940.0, 460.0, 1000.0, 460.0], ["C9", "1", "+5V", 900.0, 460.0, 840.0, 460.0], ["J2", "6", "GND", 430.0, 215.0, 370.0, 215.0], ["J2", "7", "GND", 430.0, 205.0, 370.0, 205.0], ["J2", "2", "+5V", 430.0, 255.0, 370.0, 255.0], ["J2", "5", "+5V", 430.0, 225.0, 370.0, 225.0], ["J2", "4", "+3V3", 430.0, 235.0, 370.0, 235.0], ["J2", "8", "VIN", 430.0, 195.0, 370.0, 195.0], ["J2", "3", "RESET", 430.0, 245.0, 370.0, 245.0], ["J3", "1", "A0", 540.0, 255.0, 480.0, 255.0], ["J3", "2", "A1", 540.0, 245.0, 480.0, 245.0], ["J3", "3", "A2", 540.0, 235.0, 480.0, 235.0], ["J3", "4", "A3", 540.0, 225.0, 480.0, 225.0], ["J3", "5", "A4", 540.0, 215.0, 480.0, 215.0], ["J3", "6", "A5", 540.0, 205.0, 480.0, 205.0], ["J4", "1", "D0", 660.0, 265.0, 600.0, 265.0], ["J4", "2", "D1", 660.0, 255.0, 600.0, 255.0], ["J4", "3", "D2", 660.0, 245.0, 600.0, 245.0], ["J4", "4", "D3", 660.0, 235.0, 600.0, 235.0], ["J4", "5", "D4", 660.0, 225.0, 600.0, 225.0], ["J4", "6", "D5", 660.0, 215.0, 600.0, 215.0], ["J4", "7", "D6", 660.0, 205.0, 600.0, 205.0], ["J4", "8", "D7", 660.0, 195.0, 600.0, 195.0], ["J5", "7", "GND", 770.0, 215.0, 710.0, 215.0], ["J5", "8", "AREF", 770.0, 205.0, 710.0, 205.0], ["J5", "1", "D8", 770.0, 275.0, 710.0, 275.0], ["J5", "2", "D9", 770.0, 265.0, 710.0, 265.0], ["J5", "3", "D10", 770.0, 255.0, 710.0, 255.0], ["J5", "4", "D11", 770.0, 245.0, 710.0, 245.0], ["J5", "5", "D12", 770.0, 235.0, 710.0, 235.0], ["J5", "6", "D13", 770.0, 225.0, 710.0, 225.0], ["J5", "9", "A4", 770.0, 195.0, 710.0, 195.0], ["J5", "10", "A5", 770.0, 185.0, 710.0, 185.0], ["J6", "6", "GND", 600.0, 90.0, 660.0, 90.0], ["J6", "2", "+5V", 600.0, 110.0, 660.0, 110.0], ["J6", "5", "RESET", 560.0, 90.0, 500.0, 90.0], ["J6", "4", "D11", 600.0, 100.0, 660.0, 100.0], ["J6", "1", "D12", 560.0, 110.0, 500.0, 110.0], ["J6", "3", "D13", 560.0, 100.0, 500.0, 100.0]];
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const out = { tag: 'P3', steps: [] };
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
