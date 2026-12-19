// uno-v8-apply-p1-fix5.js —— GND 线 e4c7f2bc16cade44 回读折线在 (675..815,415) 段来回折返 3 次（create 把两条共线相邻段合并后反向排进链）；改为不含共线相邻段的最小链重建
const PAGE_UUID = '1ea7c759aced6d86';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const out = { tag: 'P1-v8-fix5' };
try {
  const TAB = PAGE_UUID + '@50890104b60a4ad58b9ec7504028c606';
  await eda.dmt_EditorControl.openDocument(PAGE_UUID).catch((e) => 'ERR ' + String(e).slice(0, 80));
  await eda.dmt_EditorControl.waitForDocumentReady(TAB, 20000).catch((e) => 'ERR ' + String(e).slice(0, 80));
  await eda.dmt_EditorControl.activateDocument(TAB).catch((e) => 'ERR ' + String(e).slice(0, 80));
  await sleep(1000);
  const cur = await eda.dmt_Schematic.getCurrentSchematicPageInfo();
  out.page = cur && cur.name; out.curUuid = cur && cur.uuid;
  if (!cur || cur.uuid !== PAGE_UUID) throw new Error('NOT_ACTIVE_PAGE:' + (cur && cur.name));

  const OLD = 'e4c7f2bc16cade44';
  const SEGS = [[680, 470, 675, 470], [675, 470, 675, 415], [675, 415, 815, 415], [815, 415, 815, 445], [815, 445, 1025, 445], [1025, 445, 1025, 420], [1025, 420, 1020, 420]];
  try { out.del = await eda.sch_PrimitiveWire.delete(OLD); } catch (e) { out.del = 'ERR ' + String(e).slice(0, 100); }
  await sleep(700);
  let w;
  try { w = await eda.sch_PrimitiveWire.create(SEGS, 'GND'); } catch (e) { out.createErr = String(e).slice(0, 200); }
  out.newId = w && w.primitiveId ? String(w.primitiveId) : null;
  out.newLine = w && w.line ? w.line : null;
  await sleep(1000);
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
  out.drc = Array.isArray(drc) ? drc.slice(0, 15).map((e) => ({ type: e.type, rule: e.rule, net: e.net })) : [];
  out.save = await eda.sch_Document.save().catch((e) => 'ERR ' + String(e).slice(0, 120));
} catch (e) { out.err = String((e && e.stack) || e).slice(0, 600); }
return out;
