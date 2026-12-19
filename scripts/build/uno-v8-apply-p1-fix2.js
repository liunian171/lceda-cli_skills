// uno-v8-apply-p1-fix2.js —— 4 根保留旧线各带重复 Name 属性（delete 属性返回 false，DRC 报 ONENETNAME）→ 删线重建（单一 Name），Name 回原位
const PAGE_UUID = '1ea7c759aced6d86';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const out = { tag: 'P1-v8-fix2', steps: [] };
try {
  const TAB = PAGE_UUID + '@50890104b60a4ad58b9ec7504028c606';
  await eda.dmt_EditorControl.openDocument(PAGE_UUID).catch((e) => 'ERR ' + String(e).slice(0, 80));
  await eda.dmt_EditorControl.waitForDocumentReady(TAB, 20000).catch((e) => 'ERR ' + String(e).slice(0, 80));
  await eda.dmt_EditorControl.activateDocument(TAB).catch((e) => 'ERR ' + String(e).slice(0, 80));
  await sleep(1000);
  const cur = await eda.dmt_Schematic.getCurrentSchematicPageInfo();
  out.page = cur && cur.name; out.curUuid = cur && cur.uuid;
  if (!cur || cur.uuid !== PAGE_UUID) throw new Error('NOT_ACTIVE_PAGE:' + (cur && cur.name));

  const REBUILD = [
    { old: '970e9a16bb8c326b', net: 'DTR', line: [965, 385, 905, 385], name: { x: 915, y: 385, rot: null } },
    { old: '7138b9e2503bac34', net: '+5V', line: [905, 415, 910, 415, 910, 420, 980, 420], name: { x: 942.5, y: 420, rot: null } },
    { old: '88974c4886f995e6', net: 'CH_V3', line: [815, 385, 745, 385, 745, 470, 720, 470], name: { x: 745, y: 427.5, rot: 90 } },
    { old: '7838d264207e8de2', net: 'GND', line: [815, 415, 810, 415, 810, 445, 1025, 445, 1025, 420, 1020, 420, 675, 415, 810, 415, 675, 415, 675, 470, 680, 470], name: { x: 745, y: 415, rot: null } },
  ];
  out.steps = [];
  for (const r of REBUILD) {
    const st = { old: r.old, net: r.net };
    try { st.del = await eda.sch_PrimitiveWire.delete(r.old); } catch (e) { st.del = 'ERR ' + String(e).slice(0, 100); }
    await sleep(600);
    let w;
    try { w = await eda.sch_PrimitiveWire.create(r.line, r.net); } catch (e) { st.create = 'ERR ' + String(e).slice(0, 160); }
    st.newId = w && w.primitiveId ? String(w.primitiveId) : null;
    st.newLine = w && w.line ? w.line : null;
    await sleep(900);
    if (st.newId) {
      const attrs = (await eda.sch_PrimitiveAttribute.getAll()) || [];
      const na = attrs.filter((a) => a.parentPrimitiveId === st.newId && a.key === 'Name');
      st.nameAttrs = na.map((a) => ({ id: a.primitiveId, val: a.value, x: a.x, y: a.y, rot: a.rotation }));
      if (na.length === 1) {
        try {
          await eda.sch_PrimitiveAttribute.modify(na[0].primitiveId, { x: r.name.x, y: r.name.y, rotation: r.name.rot });
          st.nameMoved = true;
        } catch (e) { st.nameMoved = 'ERR ' + String(e).slice(0, 120); }
      }
    }
    out.steps.push(st);
    await sleep(300);
  }
  await sleep(1500);

  const ws = (await eda.sch_PrimitiveWire.getAll()) || [];
  out.wireCount = ws.length;
  out.wires = ws.map((w) => ({ id: w.primitiveId, net: w.net, line: w.line }));
  const attrs = (await eda.sch_PrimitiveAttribute.getAll()) || [];
  out.wireAttrs = attrs.filter((a) => ws.some((w) => w.primitiveId === a.parentPrimitiveId)).map((a) => ({ id: a.primitiveId, val: a.value, x: a.x, y: a.y, rot: a.rotation, parent: a.parentPrimitiveId }));
  const drc = await eda.sch_Drc.check(true, false, true).catch((e) => 'ERR ' + String(e).slice(0, 80));
  out.drcN = Array.isArray(drc) ? drc.length : String(drc).slice(0, 120);
  out.drc = Array.isArray(drc) ? drc.slice(0, 15).map((e) => ({ type: e.type, rule: e.rule, net: e.net, prims: (e.primitives || []).map((p) => (p.designator || '') + '.' + (p.name || '') + '|' + p.primitiveId).slice(0, 6) })) : [];
  out.save = await eda.sch_Document.save().catch((e) => 'ERR ' + String(e).slice(0, 120));
} catch (e) { out.err = String((e && e.stack) || e).slice(0, 600); }
return out;
