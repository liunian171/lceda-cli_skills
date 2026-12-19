// uno-v8-apply-p1-fix.js —— 补齐 v8 首轮遗漏的 4 根同名 stub（DP2/DN2/VBUS×2），清 4 个重复 Name 属性，挪两条 U 线 Name
const PAGE_UUID = '1ea7c759aced6d86';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const out = { tag: 'P1-v8-fix', steps: [] };
try {
  const TAB = PAGE_UUID + '@50890104b60a4ad58b9ec7504028c606';
  const op = await eda.dmt_EditorControl.openDocument(PAGE_UUID).catch((e) => 'ERR ' + String(e).slice(0, 80));
  const rd = await eda.dmt_EditorControl.waitForDocumentReady(TAB, 20000).catch((e) => 'ERR ' + String(e).slice(0, 80));
  out.act = await eda.dmt_EditorControl.activateDocument(TAB).catch((e) => 'ERR ' + String(e).slice(0, 80));
  await sleep(1000);
  const cur = await eda.dmt_Schematic.getCurrentSchematicPageInfo();
  out.page = cur && cur.name; out.curUuid = cur && cur.uuid;
  if (!cur || cur.uuid !== PAGE_UUID) throw new Error('NOT_ACTIVE_PAGE:' + (cur && cur.name));

  // 1) 补 4 根 stub：DP2(B6,330,370) / DN2(B7,330,400) / VBUS A4B9(330,430) / VBUS B4A9(330,340)
  const NEW = [
    { net: 'USB_DN', segs: [[330, 400, 240, 400]] },
    { net: 'USB_DP', segs: [[330, 370, 240, 370]] },
    { net: '+5V', segs: [[330, 430, 240, 430]] },
    { net: '+5V', segs: [[330, 340, 240, 340]] },
  ];
  out.create = [];
  for (const n of NEW) {
    let r;
    try { r = await eda.sch_PrimitiveWire.create(n.segs, n.net); } catch (e) { r = 'ERR ' + String(e).slice(0, 120); }
    out.create.push([n.net, JSON.stringify(n.segs), r && r.primitiveId ? String(r.primitiveId) : String(r).slice(0, 100)]);
    await sleep(250);
  }
  await sleep(1500);

  // 2) 删 4 个重复 Name（每对保留第一个）
  const DUP = ['624240121708ff4e', 'a2c90f59cba735c4', '473689d440d489d6', 'c858a17ccbe2e138'];
  out.attrDel = [];
  for (const id of DUP) {
    let r;
    try { r = await eda.sch_PrimitiveAttribute.delete(id); } catch (e) { r = 'ERR ' + String(e).slice(0, 100); }
    out.attrDel.push([id, r]);
    await sleep(150);
  }
  await sleep(1200);

  // 3) 挪两条 U 线的 Name
  const MOVES = [
    { attr: '88f7a93308d88fd5', x: 360, y: 467 },
    { attr: 'bf8433fe564302c6', x: 352, y: 300 },
  ];
  out.attrMove = [];
  for (const m of MOVES) {
    let r;
    try { r = await eda.sch_PrimitiveAttribute.modify(m.attr, { x: m.x, y: m.y }); } catch (e) { r = 'ERR ' + String(e).slice(0, 100); }
    out.attrMove.push([m.attr, m.x, m.y, r]);
    await sleep(200);
  }
  await sleep(1200);

  // 4) 重读 + DRC + save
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
