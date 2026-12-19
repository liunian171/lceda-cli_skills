// uno-v8-apply-p1-fix4.js —— fix2/fix3 用「扁平坐标数组」调 create，回读 line 变成逐段反序拼接的锯齿折线（getState_Line 把它当折线读→误报交叉）；改为与 v8 首轮相同的「嵌套线段数组」重建 3 根多段线
const PAGE_UUID = '1ea7c759aced6d86';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const out = { tag: 'P1-v8-fix4' };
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
    { old: '7b0e06a88c729f7a', net: '+5V', segs: [[905, 415, 910, 415], [910, 415, 910, 420], [910, 420, 980, 420]], name: { x: 942.5, y: 420, rot: null } },
    { old: '31c6e88276be849e', net: 'CH_V3', segs: [[815, 385, 745, 385], [745, 385, 745, 470], [745, 470, 720, 470]], name: { x: 745, y: 427.5, rot: 90 } },
    { old: '0c95725e78829267', net: 'GND', segs: [[680, 470, 675, 470], [675, 470, 675, 415], [675, 415, 810, 415], [810, 415, 815, 415], [815, 415, 815, 445], [815, 445, 1025, 445], [1025, 445, 1025, 420], [1025, 420, 1020, 420]], name: { x: 745, y: 415, rot: null } },
  ];
  out.steps = [];
  for (const r of REBUILD) {
    const st = { old: r.old, net: r.net };
    try { st.del = await eda.sch_PrimitiveWire.delete(r.old); } catch (e) { st.del = 'ERR ' + String(e).slice(0, 100); }
    await sleep(600);
    let w;
    try { w = await eda.sch_PrimitiveWire.create(r.segs, r.net); } catch (e) { st.create = 'ERR ' + String(e).slice(0, 160); }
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
