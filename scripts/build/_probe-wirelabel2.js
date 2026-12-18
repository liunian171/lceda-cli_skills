// 探针2：① 单次 create 多段/多折线是否只生成 1 个 Name；② 接 netflag 的无 net 导线是否会解析成 GND；③ 带 net 导线接 flag 是否正常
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
    wireAttrs: attrs.filter((a) => wireIds.has(a.parentPrimitiveId)).map((a) => ({ id: a.primitiveId, key: a.key, value: a.value, x: a.x, y: a.y, rot: a.rotation, vis: a.valueVisible, parent: a.parentPrimitiveId })),
    flags: comps.filter((c) => c.componentType === 'netflag').map((c) => ({ id: c.primitiveId, name: c.name, net: c.net, x: c.x, y: c.y, rotation: c.rotation })),
    otherAttrs: attrs.filter((a) => !wireIds.has(a.parentPrimitiveId)).length,
  });
}
try {
  const TAB = P4 + '@' + PID;
  await eda.dmt_EditorControl.openDocument(P4).catch((e) => 'ERR ' + String(e).slice(0, 80));
  await eda.dmt_EditorControl.waitForDocumentReady(TAB, 20000).catch(() => null);
  await eda.dmt_EditorControl.activateDocument(TAB).catch(() => null);
  await sleep(800);
  // ---- 先清理上次探针残留：flag 及其属性 ----
  let cs = (await eda.sch_PrimitiveComponent.getAll()) || [];
  let flagIds = cs.filter((c) => c.componentType === 'netflag').map((c) => c.primitiveId);
  out.cleanFlags = flagIds;
  for (const id of flagIds) { await eda.sch_PrimitiveComponent.delete(id); await sleep(300); }
  let at = (await eda.sch_PrimitiveAttribute.getAll()) || [];
  let orph = at.filter((a) => flagIds.includes(a.parentPrimitiveId)).map((a) => a.primitiveId);
  out.cleanAttrs = orph;
  for (const id of orph) { try { await eda.sch_PrimitiveAttribute.delete(id); } catch (e) { out.attrDelErr = String(e).slice(0, 120); } }
  await sleep(600);
  await eda.sch_Document.save();
  await sleep(1200);
  await snap('after_cleanup');
  out.drcAfterCleanup = await eda.sch_Drc.check(true, false, true);

  // ---- Test1: 一次 create 传 2 段相连折线 ----
  const w1 = await eda.sch_PrimitiveWire.create([[200, 200, 260, 200], [260, 200, 260, 260]], 'TESTB');
  await sleep(900);
  out.w1 = w1;
  await snap('after_test1');

  // ---- Test2: 一次 create 传 2 条分离线段 ----
  const w2 = await eda.sch_PrimitiveWire.create([[300, 200, 360, 200], [300, 220, 360, 220]], 'TESTC');
  await sleep(900);
  out.w2 = w2;
  await snap('after_test2');

  // ---- Test3: flag + 无 net 导线 ----
  const f3 = await eda.sch_PrimitiveComponent.createNetFlag('Ground', 'GND', 500, 300, 90, false);
  await sleep(700);
  const w3 = await eda.sch_PrimitiveWire.create([[500, 300, 580, 300]]);
  await sleep(1200);
  out.f3 = f3; out.w3 = w3;
  await snap('after_test3_nonet');
  await eda.sch_Document.save();
  await sleep(1500);
  await snap('after_test3_save');

  // ---- Test4: flag + 带 net 导线 ----
  const f4 = await eda.sch_PrimitiveComponent.createNetFlag('Ground', 'GND', 600, 400, 90, false);
  await sleep(700);
  const w4 = await eda.sch_PrimitiveWire.create([[600, 400, 680, 400]], 'GND');
  await sleep(1200);
  out.f4 = f4; out.w4 = w4;
  await snap('after_test4_net');
  out.drcMid = await eda.sch_Drc.check(true, false, true);

  // ---- 清理全部探针物 ----
  const allW = ((await eda.sch_PrimitiveWire.getAll()) || []).map((w) => w.primitiveId);
  out.delWires = allW.length ? await eda.sch_PrimitiveWire.delete(allW) : 'none';
  await sleep(500);
  cs = (await eda.sch_PrimitiveComponent.getAll()) || [];
  const fids = cs.filter((c) => c.componentType === 'netflag').map((c) => c.primitiveId);
  for (const id of fids) { await eda.sch_PrimitiveComponent.delete(id); await sleep(250); }
  at = (await eda.sch_PrimitiveAttribute.getAll()) || [];
  const left = at.filter((a) => fids.includes(a.parentPrimitiveId)).map((a) => a.primitiveId);
  for (const id of left) { try { await eda.sch_PrimitiveAttribute.delete(id); } catch (e) {} }
  await sleep(600);
  await eda.sch_Document.save();
  await sleep(1200);
  await snap('final_cleanup');
  out.drcFinal = await eda.sch_Drc.check(true, false, true);
} catch (e) { out.err = String((e && e.stack) || e).slice(0, 600); }
return out;
