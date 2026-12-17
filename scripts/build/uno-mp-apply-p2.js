// 自动生成：UNO R3 多图页重排 P2（USB与串口_2）
// 步骤：删旧线/旧框/无关标题/无关器件 → 移动保留器件 → 改标题 → 建框 → 重建桩线 → save
const PAGE_UUID = '0603b73e03590200';
const DEL_COMPS = ["280e05fd932d6c8c", "85484087b31870be", "1d273715423c50cf", "d84e9c782df9da41", "1b1a6c83e4aa5e08", "9cb81992f3adfcbd", "36b1359f3c7c1c69", "88ba925927f98b48", "fed685fcb9abe34a", "c418c2a936ae817b", "a4725e7c7747b68c", "087f55e6a1e84b88", "a4bda0ea62bf3cac", "32e46a299efc3292", "c3f2f9f4fd524674", "c6d258deefa80a87", "7484c1d08db25070", "3cd31184fec82fcb", "c96211969b900e5e", "df19e2f07471ae29"];
const MOVES = [{"id": "322736b9f4959871", "ref": "C5", "x": 520, "y": 330, "ren": "C5"}, {"id": "e4964c59dd2c8054", "ref": "C7", "x": 170, "y": 320, "ren": "C7"}, {"id": "c536c2c9879f7822", "ref": "D1", "x": 170, "y": 390}, {"id": "4b0c537525f53a42", "ref": "LED1", "x": 830, "y": 440}, {"id": "72dca07e82013723", "ref": "LED2", "x": 1030, "y": 440}, {"id": "3d574f503a8d2f9e", "ref": "R5", "x": 520, "y": 400, "ren": "R5"}, {"id": "fe1e6f85f1d6abb8", "ref": "R6", "x": 830, "y": 360, "ren": "R6"}, {"id": "db0308e21867f071", "ref": "R7", "x": 1030, "y": 360, "ren": "R7"}, {"id": "a0cb6f2430e5a60f", "ref": "SW1", "x": 520, "y": 470}, {"id": "c43d36406083d353", "ref": "U3", "x": 180, "y": 480}];
const DEL_TEXTS = ["dc387eb3d23ee43e", "04d67af7c8dba8e3", "cee44b9f380ab02a", "7ac8fb1b4f1613d9", "b92fa23745af07f0"];
const MOD_TEXTS = [{"id": "519826ea12d62485", "content": "Arduino UNO R3 最小系统板 · P2  电源 / 复位 / 状态指示", "x": 30, "y": 795}, {"id": "5c11ca21a9d481ac", "content": "3  5V / 3.3V 电源 · U3", "x": 34.0, "y": 552}, {"id": "3218faca1516cfd9", "content": "4  复位电路 · SW1", "x": 414.0, "y": 542.5}, {"id": "9afb77874af52f98", "content": "5  状态指示 · LED", "x": 724.0, "y": 505.5}];
const DEL_RECTS = ["4e81a8c9a6e7f43f", "2c50b740ee026dfb", "edd81bf6b42a6561", "0a2467da03545961", "56976f16627caa6b", "b3258fdfb50b8f99", "c96a3834910a51d6", "03214dbe58a7db96"];
const NEW_RECTS = [{"x": 26.0, "y": 548, "w": 298.0, "h": 284.5}, {"x": 406.0, "y": 538.5, "w": 228.0, "h": 265.0}, {"x": 716.0, "y": 501.5, "w": 428.0, "h": 193.5}];
const STUBS = [["U3", "1", "GND", 120, 490, 60.0, 490.0], ["U3", "3", "+5V", 120, 470, 60.0, 470.0], ["U3", "2", "+3V3", 120, 480, 60.0, 480.0], ["U3", "4", "+3V3", 230, 480, 290.0, 480.0], ["D1", "2", "+5V", 190, 390, 250.0, 390.0], ["D1", "1", "VIN", 150, 390, 90.0, 390.0], ["C7", "2", "GND", 190, 320, 250.0, 320.0], ["C7", "1", "+3V3", 150, 320, 90.0, 320.0], ["SW1", "4", "GND", 540, 450, 600.0, 450.0], ["SW1", "3", "GND", 500, 450, 440.0, 450.0], ["SW1", "1", "RESET", 500, 480, 440.0, 480.0], ["SW1", "2", "RESET", 540, 480, 600.0, 480.0], ["R5", "2", "+5V", 540, 400, 600.0, 400.0], ["R5", "1", "RESET", 500, 400, 440.0, 400.0], ["C5", "2", "RESET", 540, 330, 600.0, 330.0], ["C5", "1", "DTR", 500, 330, 440.0, 330.0], ["LED1", "1", "GND", 810, 440, 750.0, 440.0], ["LED1", "2", "PWR_LED", 850, 440, 910.0, 440.0], ["R6", "1", "+5V", 810, 360, 750.0, 360.0], ["R6", "2", "PWR_LED", 850, 360, 910.0, 360.0], ["LED2", "2", "GND", 1050, 435, 1110.0, 435.0], ["LED2", "1", "D13_LED", 1010, 435, 950.0, 435.0], ["R7", "2", "D13_LED", 1050, 360, 1110.0, 360.0], ["R7", "1", "D13", 1010, 360, 950.0, 360.0]];
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const out = { tag: 'P2', steps: [] };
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
