// 自动生成：UNO R3 多图页重排 P3（USB与串口_1）
// 步骤：删旧线/旧框/无关标题/无关器件 → 移动保留器件 → 改标题 → 建框 → 重建桩线 → save
const PAGE_UUID = '602cb164be67eaef';
const DEL_COMPS = ["280e05fd932d6c8c", "85484087b31870be", "1d273715423c50cf", "d84e9c782df9da41", "1b1a6c83e4aa5e08", "9cb81992f3adfcbd", "c536c2c9879f7822", "c43d36406083d353", "36b1359f3c7c1c69", "e4964c59dd2c8054", "88ba925927f98b48", "322736b9f4959871", "3d574f503a8d2f9e", "a0cb6f2430e5a60f", "4b0c537525f53a42", "fe1e6f85f1d6abb8", "db0308e21867f071", "72dca07e82013723"];
const MOVES = [{"id": "fed685fcb9abe34a", "ref": "C2", "x": 560, "y": 470, "ren": "C2"}, {"id": "a4bda0ea62bf3cac", "ref": "C3", "x": 230, "y": 650, "ren": "C3"}, {"id": "32e46a299efc3292", "ref": "C4", "x": 230, "y": 510, "ren": "C4"}, {"id": "c418c2a936ae817b", "ref": "C8", "x": 750, "y": 470, "ren": "C8"}, {"id": "a4725e7c7747b68c", "ref": "C9", "x": 940, "y": 470, "ren": "C9"}, {"id": "c6d258deefa80a87", "ref": "J2", "x": 450, "y": 260, "ren": "J2"}, {"id": "3cd31184fec82fcb", "ref": "J3", "x": 560, "y": 260, "ren": "J3"}, {"id": "7484c1d08db25070", "ref": "J4", "x": 680, "y": 260, "ren": "J4"}, {"id": "c96211969b900e5e", "ref": "J5", "x": 790, "y": 260, "ren": "J5"}, {"id": "df19e2f07471ae29", "ref": "J6", "x": 580, "y": 130, "ren": "J6"}, {"id": "c3f2f9f4fd524674", "ref": "U1", "x": 750, "y": 610, "ren": "U1"}, {"id": "087f55e6a1e84b88", "ref": "Y1", "x": 230, "y": 580, "ren": "Y1"}];
const DEL_TEXTS = ["dc387eb3d23ee43e", "04d67af7c8dba8e3", "5c11ca21a9d481ac", "3218faca1516cfd9", "9afb77874af52f98"];
const MOD_TEXTS = [{"id": "519826ea12d62485", "content": "Arduino UNO R3 最小系统板 · P3  ATmega328P 主控 / 晶振 / 排针", "x": 30, "y": 795}, {"id": "cee44b9f380ab02a", "content": "6  16MHz 晶振 Y1", "x": 124.0, "y": 710.5}, {"id": "7ac8fb1b4f1613d9", "content": "7  ATmega328P-AU 主控 U1", "x": 454.0, "y": 747}, {"id": "b92fa23745af07f0", "content": "8  UNO R3 排针 · J2-J6", "x": 344.0, "y": 367}];
const DEL_RECTS = ["4e81a8c9a6e7f43f", "2c50b740ee026dfb", "edd81bf6b42a6561", "0a2467da03545961", "56976f16627caa6b", "b3258fdfb50b8f99", "c96a3834910a51d6", "03214dbe58a7db96"];
const NEW_RECTS = [{"x": 116.0, "y": 706.5, "w": 228.0, "h": 253.0}, {"x": 446.0, "y": 743, "w": 608.0, "h": 329.5}, {"x": 336.0, "y": 363, "w": 498.0, "h": 301}];
const STUBS = [["C3", "2", "GND", 245, 650, 305.0, 650.0], ["C3", "1", "XTAL1", 215, 650, 155.0, 650.0], ["Y1", "1", "XTAL1", 210, 580, 150.0, 580.0], ["Y1", "2", "XTAL2", 250, 580, 310.0, 580.0], ["C4", "2", "GND", 245, 510, 305.0, 510.0], ["C4", "1", "XTAL2", 215, 510, 155.0, 510.0], ["U1", "3", "GND", 580, 665, 520.0, 665.0], ["U1", "5", "GND", 580, 645, 520.0, 645.0], ["U1", "21", "GND", 920, 575, 980.0, 575.0], ["U1", "4", "+5V", 580, 655, 520.0, 655.0], ["U1", "6", "+5V", 580, 635, 520.0, 635.0], ["U1", "18", "+5V", 920, 545, 980.0, 545.0], ["U1", "29", "RESET", 920, 655, 980.0, 655.0], ["U1", "20", "AREF", 920, 565, 980.0, 565.0], ["U1", "7", "XTAL1", 580, 625, 520.0, 625.0], ["U1", "8", "XTAL2", 580, 615, 520.0, 615.0], ["U1", "30", "D0", 920, 665, 980.0, 665.0], ["U1", "31", "D1", 920, 675, 980.0, 675.0], ["U1", "32", "D2", 920, 685, 980.0, 685.0], ["U1", "1", "D3", 580, 685, 520.0, 685.0], ["U1", "2", "D4", 580, 675, 520.0, 675.0], ["U1", "9", "D5", 580, 605, 520.0, 605.0], ["U1", "10", "D6", 580, 595, 520.0, 595.0], ["U1", "11", "D7", 580, 585, 520.0, 585.0], ["U1", "12", "D8", 580, 575, 520.0, 575.0], ["U1", "13", "D9", 580, 565, 520.0, 565.0], ["U1", "14", "D10", 580, 555, 520.0, 555.0], ["U1", "15", "D11", 580, 545, 520.0, 545.0], ["U1", "16", "D12", 580, 535, 520.0, 535.0], ["U1", "17", "D13", 920, 535, 980.0, 535.0], ["U1", "23", "A0", 920, 595, 980.0, 595.0], ["U1", "24", "A1", 920, 605, 980.0, 605.0], ["U1", "25", "A2", 920, 615, 980.0, 615.0], ["U1", "26", "A3", 920, 625, 980.0, 625.0], ["U1", "27", "A4", 920, 635, 980.0, 635.0], ["U1", "28", "A5", 920, 645, 980.0, 645.0], ["C2", "2", "GND", 580, 470, 640.0, 470.0], ["C2", "1", "AREF", 540, 470, 480.0, 470.0], ["C8", "2", "GND", 770, 470, 830.0, 470.0], ["C8", "1", "+5V", 730, 470, 670.0, 470.0], ["C9", "2", "GND", 960, 470, 1020.0, 470.0], ["C9", "1", "+5V", 920, 470, 860.0, 470.0], ["J2", "6", "GND", 430, 245, 370.0, 245.0], ["J2", "7", "GND", 430, 235, 370.0, 235.0], ["J2", "2", "+5V", 430, 285, 370.0, 285.0], ["J2", "5", "+5V", 430, 255, 370.0, 255.0], ["J2", "4", "+3V3", 430, 265, 370.0, 265.0], ["J2", "8", "VIN", 430, 225, 370.0, 225.0], ["J2", "3", "RESET", 430, 275, 370.0, 275.0], ["J3", "1", "A0", 540, 285, 480.0, 285.0], ["J3", "2", "A1", 540, 275, 480.0, 275.0], ["J3", "3", "A2", 540, 265, 480.0, 265.0], ["J3", "4", "A3", 540, 255, 480.0, 255.0], ["J3", "5", "A4", 540, 245, 480.0, 245.0], ["J3", "6", "A5", 540, 235, 480.0, 235.0], ["J4", "1", "D0", 660, 295, 600.0, 295.0], ["J4", "2", "D1", 660, 285, 600.0, 285.0], ["J4", "3", "D2", 660, 275, 600.0, 275.0], ["J4", "4", "D3", 660, 265, 600.0, 265.0], ["J4", "5", "D4", 660, 255, 600.0, 255.0], ["J4", "6", "D5", 660, 245, 600.0, 245.0], ["J4", "7", "D6", 660, 235, 600.0, 235.0], ["J4", "8", "D7", 660, 225, 600.0, 225.0], ["J5", "7", "GND", 770, 245, 710.0, 245.0], ["J5", "8", "AREF", 770, 235, 710.0, 235.0], ["J5", "1", "D8", 770, 305, 710.0, 305.0], ["J5", "2", "D9", 770, 295, 710.0, 295.0], ["J5", "3", "D10", 770, 285, 710.0, 285.0], ["J5", "4", "D11", 770, 275, 710.0, 275.0], ["J5", "5", "D12", 770, 265, 710.0, 265.0], ["J5", "6", "D13", 770, 255, 710.0, 255.0], ["J5", "9", "A4", 770, 225, 710.0, 225.0], ["J5", "10", "A5", 770, 215, 710.0, 215.0], ["J6", "6", "GND", 600, 120, 660.0, 120.0], ["J6", "2", "+5V", 600, 140, 660.0, 140.0], ["J6", "5", "RESET", 560, 120, 500.0, 120.0], ["J6", "4", "D11", 600, 130, 660.0, 130.0], ["J6", "1", "D12", 560, 140, 500.0, 140.0], ["J6", "3", "D13", 560, 130, 500.0, 130.0]];
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const out = { tag: 'P3', steps: [] };
try {
  const op = await eda.dmt_EditorControl.openDocument(PAGE_UUID).catch((e) => 'ERR ' + String(e).slice(0, 80));
  const rd = await eda.dmt_EditorControl.waitForDocumentReady(PAGE_UUID, 20000).catch((e) => 'ERR ' + String(e).slice(0, 80));
  await sleep(1200);
  const cur = await eda.dmt_Schematic.getCurrentSchematicPageInfo();
  out.page = cur && cur.name; out.open = op; out.ready = rd;
  // 1) 删旧导线
  const ws = (await eda.sch_PrimitiveWire.getAll()) || [];
  const wids = ws.map((w) => w.primitiveId);
  out.wireIds = wids.length;
  if (wids.length) out.wireDel = await eda.sch_PrimitiveWire.delete(wids).catch((e) => 'ERR ' + String(e).slice(0, 80));
  await sleep(900);
  out.wiresAfterDel = ((await eda.sch_PrimitiveWire.getAll()) || []).length;
  // 2) 删旧框
  if (DEL_RECTS.length) out.rectDel = await eda.sch_PrimitiveRectangle.delete(DEL_RECTS).catch((e) => 'ERR ' + String(e).slice(0, 80));
  await sleep(500);
  out.rectsAfterDel = ((await eda.sch_PrimitiveRectangle.getAll()) || []).length;
  // 3) 删无关标题
  if (DEL_TEXTS.length) out.textDel = await eda.sch_PrimitiveText.delete(DEL_TEXTS).catch((e) => 'ERR ' + String(e).slice(0, 80));
  await sleep(500);
  out.textsAfterDel = ((await eda.sch_PrimitiveText.getAll()) || []).length;
  // 4) 删无关器件
  if (DEL_COMPS.length) out.compDel = await eda.sch_PrimitiveComponent.delete(DEL_COMPS).catch((e) => 'ERR ' + String(e).slice(0, 80));
  await sleep(1000);
  const csAfter = (await eda.sch_PrimitiveComponent.getAll()) || [];
  out.compsAfterDel = csAfter.length;
  out.leftDes = csAfter.map((c) => { try { return c.getState_Designator(); } catch (e) { return null; } });
  // 5) 移动保留器件
  out.moved = 0; out.moveErr = [];
  for (let i = 0; i < MOVES.length; i++) {
    const m = MOVES[i];
    try {
      const opt = { x: m.x, y: m.y };
      if (m.ren) opt.designator = m.ren;
      const r = await eda.sch_PrimitiveComponent.modify(m.id, opt);
      if (r) out.moved++; else out.moveErr.push([m.ref, String(r).slice(0, 60)]);
    } catch (e) { out.moveErr.push([m.ref, String(e).slice(0, 80)]); }
    if (i % 5 === 4) await sleep(90);
  }
  await sleep(800);
  // 6) 改标题
  out.textMod = 0; out.textErr = [];
  for (const t of MOD_TEXTS) {
    try {
      const r = await eda.sch_PrimitiveText.modify(t.id, { x: t.x, y: t.y, content: t.content });
      if (r) out.textMod++; else out.textErr.push([t.content, String(r).slice(0, 60)]);
    } catch (e) { out.textErr.push([t.content, String(e).slice(0, 80)]); }
    await sleep(120);
  }
  // 7) 建框
  out.rects = 0; out.rectErr = [];
  for (const r of NEW_RECTS) {
    try {
      const ret = await eda.sch_PrimitiveRectangle.create(r.x, r.y, r.w, r.h, 6, 0, '#FFA500', 'none', 2, null, null);
      if (ret) out.rects++;
    } catch (e) { out.rectErr.push(String(e).slice(0, 100)); }
    await sleep(150);
  }
  // 8) 建桩线
  out.created = 0; out.stubErr = [];
  for (let i = 0; i < STUBS.length; i++) {
    const [ref, pin, net, x1, y1, x2, y2] = STUBS[i];
    try {
      const w = await eda.sch_PrimitiveWire.create([[x1, y1, x2, y2]], net);
      if (w && w.primitiveId) out.created++;
      else out.stubErr.push([ref, pin, net, 'ret']);
    } catch (e) { out.stubErr.push([ref, pin, net, String(e).slice(0, 100)]); }
    if (i % 15 === 14) await sleep(100);
  }
  await sleep(1200);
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
