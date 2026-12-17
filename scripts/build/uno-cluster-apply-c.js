// 自动生成：UNO R3 元件簇整理 C 步——更新 8 个簇标题 + 建 8 个矩形框（FE Text.modify / Rectangle.create）
const CLUSTERS = [{"id": 1, "name": "USB-C 输入", "core": ["J1"], "members": ["J1", "R1", "R2", "R3", "R4"], "box": [26, 496, 304, 754], "title": "1  USB-C 输入 · J1", "title_xy": [34, 758.0]}, {"id": 2, "name": "CH340C USB-UART", "core": ["U2"], "members": ["U2", "C1", "C6"], "box": [331, 493.5, 529, 753], "title": "2  CH340C USB-UART · U2", "title_xy": [339, 757.0]}, {"id": 3, "name": "5V / 3.3V 电源", "core": ["U3"], "members": ["U3", "D1", "C7"], "box": [566, 543.5, 784, 748], "title": "3  5V / 3.3V 电源 · U3", "title_xy": [574, 752.0]}, {"id": 4, "name": "复位电路", "core": ["SW1"], "members": ["SW1", "R5", "C5"], "box": [816, 563.5, 964, 748.5], "title": "4  复位电路 · SW1", "title_xy": [824, 752.5]}, {"id": 5, "name": "状态指示", "core": ["LED1", "LED2"], "members": ["LED1", "R6", "LED2", "R7"], "box": [996, 508, 1144, 756.5], "title": "5  状态指示 · LED", "title_xy": [1004, 760.5]}, {"id": 6, "name": "16MHz 晶振", "core": ["Y1"], "members": ["C3", "Y1", "C4"], "box": [26, 233.5, 174, 416.5], "title": "6  16MHz 晶振 Y1", "title_xy": [34, 420.5]}, {"id": 7, "name": "ATmega328P-AU 主控", "core": ["U1"], "members": ["U1", "C2", "C8", "C9"], "box": [256, 133.5, 704, 413], "title": "7  ATmega328P-AU 主控 U1", "title_xy": [264, 417.0]}, {"id": 8, "name": "UNO R3 排针", "core": ["J2", "J3", "J4", "J5", "J6"], "members": ["J2", "J3", "J4", "J5", "J6"], "box": [796, 172, 1144, 413], "title": "8  UNO R3 排针 · J2-J6", "title_xy": [804, 417.0]}];
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const out = { stage: 'C', texts: [], rects: [], errors: [] };
try {
  const texts = (await eda.sch_PrimitiveText.getAll()) || [];
  out.textBefore = texts.length;
  for (const c of CLUSTERS) {
    const num = String(c.id) + '  ';
    const t = texts.find((x) => String(x.content || '').indexOf(num) === 0);
    if (!t) { out.errors.push('TEXT_NOT_FOUND ' + c.id); continue; }
    try {
      const r = await eda.sch_PrimitiveText.modify(t.primitiveId, { x: c.title_xy[0], y: c.title_xy[1], content: c.title });
      out.texts.push({ id: t.primitiveId, ok: !!r, content: c.title, x: c.title_xy[0], y: c.title_xy[1] });
    } catch (e) { out.errors.push('TEXT_MODIFY ' + c.id + ' ' + String(e).slice(0, 140)); }
  }
  const oldRects = (await eda.sch_PrimitiveRectangle.getAll().catch(() => [])) || [];
  if (oldRects.length) {
    await eda.sch_PrimitiveRectangle.delete(oldRects.map((r) => r.primitiveId)).catch(() => null);
    await sleep(500);
  }
  for (const c of CLUSTERS) {
    const b = c.box; // [minX,minY,maxX,maxY]
    const w = Math.round((b[2] - b[0]) * 10) / 10, h = Math.round((b[3] - b[1]) * 10) / 10;
    try {
      const r = await eda.sch_PrimitiveRectangle.create(b[0], b[3], w, h, 6, 0, '#FFA500', 'none', 2, null, null);
      out.rects.push({ id: r && r.primitiveId ? r.primitiveId : null, cluster: c.id, x: b[0], yTop: b[3], w, h });
    } catch (e) { out.errors.push('RECT_CREATE ' + c.id + ' ' + String(e).slice(0, 140)); }
    await sleep(120);
  }
  await sleep(800);
  out.rectCount = ((await eda.sch_PrimitiveRectangle.getAll().catch(() => [])) || []).length;
  const drc = await eda.sch_Drc.check(true, false, true).catch((e) => 'ERR ' + String(e).slice(0, 120));
  out.drcN = Array.isArray(drc) ? drc.length : String(drc).slice(0, 120);
  out.save = await eda.sch_Document.save().catch((e) => 'ERR ' + String(e).slice(0, 100));
} catch (e) { out.errors.push(String(e).slice(0, 300)); }
return out;
