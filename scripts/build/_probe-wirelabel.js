// 探针：验证 sch_PrimitiveWire.create(segs, net) 是否自动生成 Name 标签、删线是否连带删标签、netflag 是否参与连通
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const P4 = '0fd386047b36706a';
const PID = '50890104b60a4ad58b9ec7504028c606';
const out = { steps: [] };
async function snap(tag) {
  const ws = (await eda.sch_PrimitiveWire.getAll()) || [];
  const attrs = (await eda.sch_PrimitiveAttribute.getAll()) || [];
  const comps = (await eda.sch_PrimitiveComponent.getAll()) || [];
  const wireIds = new Set(ws.map((w) => w.primitiveId));
  out.steps.push({
    tag,
    wires: ws.map((w) => ({ id: w.primitiveId, net: w.net, segs: w.segs })),
    attrs: attrs.map((a) => ({ id: a.primitiveId, key: a.key, value: a.value, x: a.x, y: a.y, vis: a.valueVisible, parent: a.parentPrimitiveId, onWire: wireIds.has(a.parentPrimitiveId) })),
    comps: comps.map((c) => ({ id: c.primitiveId, type: c.componentType, des: c.designator })),
  });
}
try {
  const TAB = P4 + '@' + PID;
  const op = await eda.dmt_EditorControl.openDocument(P4).catch((e) => 'ERR ' + String(e).slice(0, 80));
  const rd = await eda.dmt_EditorControl.waitForDocumentReady(TAB, 20000).catch((e) => 'ERR ' + String(e).slice(0, 80));
  out.act = await eda.dmt_EditorControl.activateDocument(TAB).catch((e) => 'ERR ' + String(e).slice(0, 80));
  await sleep(800);
  const cur = await eda.dmt_Schematic.getCurrentSchematicPageInfo();
  out.page = cur && cur.name;
  await snap('before');

  const w1 = await eda.sch_PrimitiveWire.create([[200, 300, 260, 300]], 'TESTA');
  await sleep(700);
  out.w1 = w1;
  await snap('after_w1_net');

  const w2 = await eda.sch_PrimitiveWire.create([[260, 300, 260, 360]], 'TESTA');
  await sleep(700);
  out.w2 = w2;
  await snap('after_w2_samenet');

  const f1 = await eda.sch_PrimitiveComponent.createNetFlag('Ground', 'GND', 400, 300, 0, false);
  await sleep(700);
  out.f1 = f1;
  await snap('after_flag_GND');

  const w3 = await eda.sch_PrimitiveWire.create([[400, 300, 450, 300]]);
  await sleep(700);
  out.w3 = w3;
  await snap('after_w3_nonet');

  const drc = await eda.sch_Drc.check(true, false, true).catch((e) => 'ERR ' + String(e).slice(0, 120));
  out.drc = Array.isArray(drc) ? drc.map((e) => e.type + ':' + (e.rule || '')) : String(drc).slice(0, 200);

  // cleanup: delete wires then see attrs
  const ws = (await eda.sch_PrimitiveWire.getAll()) || [];
  out.delWires = await eda.sch_PrimitiveWire.delete(ws.map((w) => w.primitiveId)).catch((e) => 'ERR ' + String(e).slice(0, 120));
  await sleep(800);
  await snap('after_wire_delete');
  const attrs2 = (await eda.sch_PrimitiveAttribute.getAll()) || [];
  const orphans = attrs2.filter((a) => ['TESTA', 'GND'].includes(a.value));
  out.orphans = orphans.map((a) => a.primitiveId);
  if (orphans.length) out.delAttrs = await eda.sch_PrimitiveAttribute.delete(orphans.map((a) => a.primitiveId)).catch((e) => 'ERR ' + String(e).slice(0, 120));
  await sleep(500);
  const comps2 = (await eda.sch_PrimitiveComponent.getAll()) || [];
  const flags = comps2.filter((c) => c.componentType === 'netflag');
  if (flags.length) out.delFlags = await eda.sch_PrimitiveComponent.delete(flags.map((c) => c.primitiveId)).catch((e) => 'ERR ' + String(e).slice(0, 120));
  await sleep(500);
  await snap('after_cleanup');
  out.save = await eda.sch_Document.save().catch((e) => 'ERR ' + String(e).slice(0, 80));
} catch (e) { out.err = String((e && e.stack) || e).slice(0, 600); }
return out;
