// 自动生成：UNO R3 多图页布局 v3 P1（USB输入与串口）——扩框占满图页 + 簇居中
// 步骤：删旧导线/旧框 → 平移器件到新簇位置 → 挪簇标题 → 建新框 → 重建桩线 → save
const PAGE_UUID = '1ea7c759aced6d86';
const MOVES = [{"id": "280e05fd932d6c8c", "ref": "J1", "x": 280.0, "y": 380.0}, {"id": "1d273715423c50cf", "ref": "R1", "x": 440.0, "y": 480.0}, {"id": "d84e9c782df9da41", "ref": "R2", "x": 440.0, "y": 420.0}, {"id": "1b1a6c83e4aa5e08", "ref": "R3", "x": 440.0, "y": 350.0}, {"id": "9cb81992f3adfcbd", "ref": "R4", "x": 440.0, "y": 290.0}, {"id": "85484087b31870be", "ref": "U2", "x": 940.0, "y": 550.0}, {"id": "88ba925927f98b48", "ref": "C1", "x": 940.0, "y": 440.0}, {"id": "36b1359f3c7c1c69", "ref": "C6", "x": 940.0, "y": 360.0}];
const TEXTS = [{"id": "dc387eb3d23ee43e", "content": "1  USB-C 输入 · J1", "x": 28.0, "y": 764.0}, {"id": "04d67af7c8dba8e3", "content": "2  CH340C USB-UART · U2", "x": 728.0, "y": 764.0}];
const DEL_RECTS = ["98d6450ee1f920ca", "ff705879556040fe"];
const NEW_RECTS = [{"x": 20.0, "y": 760.0, "w": 670.0, "h": 740.0}, {"x": 720.0, "y": 760.0, "w": 430.0, "h": 580.0}];
const STUBS = [["J1", "A1B12", "GND", 250.0, 440.0, 190.0, 440.0], ["J1", "B1A12", "GND", 250.0, 330.0, 190.0, 330.0], ["J1", "1", "GND", 300.0, 460.0, 300.0, 520.0], ["J1", "2", "GND", 300.0, 310.0, 300.0, 250.0], ["J1", "3", "GND", 310.0, 310.0, 310.0, 250.0], ["J1", "4", "GND", 310.0, 460.0, 310.0, 520.0], ["J1", "A4B9", "+5V", 250.0, 430.0, 190.0, 430.0], ["J1", "B4A9", "+5V", 250.0, 340.0, 190.0, 340.0], ["J1", "A6", "USB_DP", 250.0, 390.0, 190.0, 390.0], ["J1", "B6", "USB_DP", 250.0, 370.0, 190.0, 370.0], ["J1", "A7", "USB_DN", 250.0, 380.0, 190.0, 380.0], ["J1", "B7", "USB_DN", 250.0, 400.0, 190.0, 400.0], ["J1", "A5", "CC1", 250.0, 410.0, 190.0, 410.0], ["J1", "B5", "CC2", 250.0, 350.0, 190.0, 350.0], ["R1", "1", "USB_DP", 420.0, 480.0, 360.0, 480.0], ["R1", "2", "UD_P", 460.0, 480.0, 520.0, 480.0], ["R2", "1", "USB_DN", 420.0, 420.0, 360.0, 420.0], ["R2", "2", "UD_N", 460.0, 420.0, 520.0, 420.0], ["R3", "2", "GND", 460.0, 350.0, 520.0, 350.0], ["R3", "1", "CC1", 420.0, 350.0, 360.0, 350.0], ["R4", "2", "GND", 460.0, 290.0, 520.0, 290.0], ["R4", "1", "CC2", 420.0, 290.0, 360.0, 290.0], ["U2", "1", "GND", 895.0, 585.0, 835.0, 585.0], ["U2", "16", "+5V", 985.0, 585.0, 1045.0, 585.0], ["U2", "13", "DTR", 985.0, 555.0, 1045.0, 555.0], ["U2", "4", "CH_V3", 895.0, 555.0, 835.0, 555.0], ["U2", "5", "UD_P", 895.0, 545.0, 835.0, 545.0], ["U2", "6", "UD_N", 895.0, 535.0, 835.0, 535.0], ["U2", "2", "D0", 895.0, 575.0, 835.0, 575.0], ["U2", "3", "D1", 895.0, 565.0, 835.0, 565.0], ["C1", "2", "GND", 960.0, 440.0, 1020.0, 440.0], ["C1", "1", "CH_V3", 920.0, 440.0, 860.0, 440.0], ["C6", "2", "GND", 960.0, 360.0, 1020.0, 360.0], ["C6", "1", "+5V", 920.0, 360.0, 860.0, 360.0]];
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const out = { tag: 'P1', steps: [] };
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
