// uno-v8-apply-p1-fix3.js —— 重建被删的 GND 线（原线 7838d264207e8de2 含回折 810,415→675,415→810,415，create 拒绝；改为单根不回折折线，覆盖同一组三个端点 U2.1(815,415)/C6.2(1020,420)/C1.2(680,470)）
const PAGE_UUID = '1ea7c759aced6d86';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const out = { tag: 'P1-v8-fix3' };
try {
  const TAB = PAGE_UUID + '@50890104b60a4ad58b9ec7504028c606';
  await eda.dmt_EditorControl.openDocument(PAGE_UUID).catch((e) => 'ERR ' + String(e).slice(0, 80));
  await eda.dmt_EditorControl.waitForDocumentReady(TAB, 20000).catch((e) => 'ERR ' + String(e).slice(0, 80));
  await eda.dmt_EditorControl.activateDocument(TAB).catch((e) => 'ERR ' + String(e).slice(0, 80));
  await sleep(1000);
  const cur = await eda.dmt_Schematic.getCurrentSchematicPageInfo();
  out.page = cur && cur.name; out.curUuid = cur && cur.uuid;
  if (!cur || cur.uuid !== PAGE_UUID) throw new Error('NOT_ACTIVE_PAGE:' + (cur && cur.name));

  const LINE = [680, 470, 675, 470, 675, 415, 810, 415, 815, 415, 815, 445, 1025, 445, 1025, 420, 1020, 420];
  let w;
  try { w = await eda.sch_PrimitiveWire.create(LINE, 'GND'); } catch (e) { out.createErr = String(e).slice(0, 200); }
  out.newId = w && w.primitiveId ? String(w.primitiveId) : null;
  out.newLine = w && w.line ? w.line : null;
  await sleep(1200);
  if (out.newId) {
    const attrs = (await eda.sch_PrimitiveAttribute.getAll()) || [];
    const na = attrs.filter((a) => a.parentPrimitiveId === out.newId && a.key === 'Name');
    out.nameAttrs = na.map((a) => ({ id: a.primitiveId, val: a.value, x: a.x, y: a.y, rot: a.rotation }));
    if (na.length === 1) {
      try {
        await eda.sch_PrimitiveAttribute.modify(na[0].primitiveId, { x: 745, y: 415, rotation: null });
        out.nameMoved = true;
      } catch (e) { out.nameMoved = 'ERR ' + String(e).slice(0, 120); }
    }
    await sleep(800);
    const attrs2 = (await eda.sch_PrimitiveAttribute.getAll()) || [];
    out.nameAfter = attrs2.filter((a) => a.parentPrimitiveId === out.newId && a.key === 'Name').map((a) => ({ id: a.primitiveId, val: a.value, x: a.x, y: a.y, rot: a.rotation }));
  }
  await sleep(1200);
  const ws = (await eda.sch_PrimitiveWire.getAll()) || [];
  out.wireCount = ws.length;
  out.wires = ws.map((w2) => ({ id: w2.primitiveId, net: w2.net, line: w2.line }));
  const attrs = (await eda.sch_PrimitiveAttribute.getAll()) || [];
  out.wireAttrs = attrs.filter((a) => ws.some((w2) => w2.primitiveId === a.parentPrimitiveId)).map((a) => ({ id: a.primitiveId, val: a.value, x: a.x, y: a.y, rot: a.rotation, parent: a.parentPrimitiveId }));
  const drc = await eda.sch_Drc.check(true, false, true).catch((e) => 'ERR ' + String(e).slice(0, 80));
  out.drcN = Array.isArray(drc) ? drc.length : String(drc).slice(0, 120);
  out.drc = Array.isArray(drc) ? drc.slice(0, 15).map((e) => ({ type: e.type, rule: e.rule, net: e.net, prims: (e.primitives || []).map((p) => (p.designator || '') + '.' + (p.name || '') + '|' + p.primitiveId).slice(0, 6) })) : [];
  out.save = await eda.sch_Document.save().catch((e) => 'ERR ' + String(e).slice(0, 120));
} catch (e) { out.err = String((e && e.stack) || e).slice(0, 600); }
return out;
