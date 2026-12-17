// 自动生成：UNO R3 多图页重排 P1（USB与串口）
// 步骤：删旧线/旧框/无关标题/无关器件 → 移动保留器件 → 改标题 → 建框 → 重建桩线 → save
const PAGE_UUID = '1ea7c759aced6d86';
const DEL_COMPS = ["c536c2c9879f7822", "c43d36406083d353", "e4964c59dd2c8054", "fed685fcb9abe34a", "c418c2a936ae817b", "a4725e7c7747b68c", "322736b9f4959871", "087f55e6a1e84b88", "a4bda0ea62bf3cac", "32e46a299efc3292", "3d574f503a8d2f9e", "a0cb6f2430e5a60f", "4b0c537525f53a42", "fe1e6f85f1d6abb8", "db0308e21867f071", "72dca07e82013723", "c3f2f9f4fd524674", "c6d258deefa80a87", "7484c1d08db25070", "3cd31184fec82fcb", "c96211969b900e5e", "df19e2f07471ae29"];
const MOVES = [{"id": "88ba925927f98b48", "ref": "C1", "x": 860, "y": 370}, {"id": "36b1359f3c7c1c69", "ref": "C6", "x": 860, "y": 290}, {"id": "280e05fd932d6c8c", "ref": "J1", "x": 300, "y": 400}, {"id": "1d273715423c50cf", "ref": "R1", "x": 460, "y": 500}, {"id": "d84e9c782df9da41", "ref": "R2", "x": 460, "y": 440}, {"id": "1b1a6c83e4aa5e08", "ref": "R3", "x": 460, "y": 370}, {"id": "9cb81992f3adfcbd", "ref": "R4", "x": 460, "y": 310}, {"id": "85484087b31870be", "ref": "U2", "x": 860, "y": 480}];
const DEL_TEXTS = ["5c11ca21a9d481ac", "3218faca1516cfd9", "9afb77874af52f98", "cee44b9f380ab02a", "7ac8fb1b4f1613d9", "b92fa23745af07f0"];
const MOD_TEXTS = [{"id": "519826ea12d62485", "content": "Arduino UNO R3 最小系统板 · P1  USB 输入与 CH340C 串口", "x": 30, "y": 795}, {"id": "dc387eb3d23ee43e", "content": "1  USB-C 输入 · J1", "x": 184.0, "y": 578.0}, {"id": "04d67af7c8dba8e3", "content": "2  CH340C USB-UART · U2", "x": 729.0, "y": 577}];
const DEL_RECTS = ["4e81a8c9a6e7f43f", "2c50b740ee026dfb", "edd81bf6b42a6561", "0a2467da03545961", "56976f16627caa6b", "b3258fdfb50b8f99", "c96a3834910a51d6", "03214dbe58a7db96"];
const NEW_RECTS = [{"x": 176.0, "y": 574.0, "w": 398.0, "h": 338.0}, {"x": 721.0, "y": 573, "w": 278.0, "h": 339.5}];
const STUBS = [["J1", "A1B12", "GND", 270, 460, 210.0, 460.0], ["J1", "B1A12", "GND", 270, 350, 210.0, 350.0], ["J1", "1", "GND", 320, 480, 320.0, 540.0], ["J1", "2", "GND", 320, 330, 320.0, 270.0], ["J1", "3", "GND", 330, 330, 330.0, 270.0], ["J1", "4", "GND", 330, 480, 330.0, 540.0], ["J1", "A4B9", "+5V", 270, 450, 210.0, 450.0], ["J1", "B4A9", "+5V", 270, 360, 210.0, 360.0], ["J1", "A6", "USB_DP", 270, 410, 210.0, 410.0], ["J1", "B6", "USB_DP", 270, 390, 210.0, 390.0], ["J1", "A7", "USB_DN", 270, 400, 210.0, 400.0], ["J1", "B7", "USB_DN", 270, 420, 210.0, 420.0], ["J1", "A5", "CC1", 270, 430, 210.0, 430.0], ["J1", "B5", "CC2", 270, 370, 210.0, 370.0], ["R1", "1", "USB_DP", 440, 500, 380.0, 500.0], ["R1", "2", "UD_P", 480, 500, 540.0, 500.0], ["R2", "1", "USB_DN", 440, 440, 380.0, 440.0], ["R2", "2", "UD_N", 480, 440, 540.0, 440.0], ["R3", "2", "GND", 480, 370, 540.0, 370.0], ["R3", "1", "CC1", 440, 370, 380.0, 370.0], ["R4", "2", "GND", 480, 310, 540.0, 310.0], ["R4", "1", "CC2", 440, 310, 380.0, 310.0], ["U2", "1", "GND", 815, 515, 755.0, 515.0], ["U2", "16", "+5V", 905, 515, 965.0, 515.0], ["U2", "13", "DTR", 905, 485, 965.0, 485.0], ["U2", "4", "CH_V3", 815, 485, 755.0, 485.0], ["U2", "5", "UD_P", 815, 475, 755.0, 475.0], ["U2", "6", "UD_N", 815, 465, 755.0, 465.0], ["U2", "2", "D0", 815, 505, 755.0, 505.0], ["U2", "3", "D1", 815, 495, 755.0, 495.0], ["C1", "2", "GND", 880, 370, 940.0, 370.0], ["C1", "1", "CH_V3", 840, 370, 780.0, 370.0], ["C6", "2", "GND", 880, 290, 940.0, 290.0], ["C6", "1", "+5V", 840, 290, 780.0, 290.0]];
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const out = { tag: 'P1', steps: [] };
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
