// 探针3：清理 P4 残留；T 形单次 create；flag+无net导线（保存/重开后 net）；flag+带net导线；DRC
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
    wires: ws.map((w) => ({ id: w.primitiveId, net: w.net })),
    wireAttrs: attrs.filter((a) => wireIds.has(a.parentPrimitiveId) && a.key === 'Name').map((a) => ({ id: a.primitiveId, value: a.value, x: a.x, y: a.y, rot: a.rotation, vis: a.valueVisible, parent: a.parentPrimitiveId })),
    flags: comps.filter((c) => c.componentType === 'netflag').map((c) => ({ id: c.primitiveId, name: c.name, net: c.net, x: c.x, y: c.y, rotation: c.rotation })),
  });
}
async function wipe() {
  const allW = ((await eda.sch_PrimitiveWire.getAll()) || []).map((w) => w.primitiveId);
  if (allW.length) await eda.sch_PrimitiveWire.delete(allW);
  await sleep(400);
  let cs = (await eda.sch_PrimitiveComponent.getAll()) || [];
  const fids = cs.filter((c) => c.componentType === 'netflag').map((c) => c.primitiveId);
  for (const id of fids) { await eda.sch_PrimitiveComponent.delete(id); await sleep(200); }
  let at = (await eda.sch_PrimitiveAttribute.getAll()) || [];
  const left = at.filter((a) => fids.includes(a.parentPrimitiveId)).map((a) => a.primitiveId);
  for (const id of left) { try { await eda.sch_PrimitiveAttribute.delete(id); } catch (e) {} }
  await sleep(400);
}
try {
  const TAB = P4 + '@' + PID;
  await eda.dmt_EditorControl.openDocument(P4).catch((e) => 'ERR ' + String(e).slice(0, 80));
  await eda.dmt_EditorControl.waitForDocumentReady(TAB, 20000).catch(() => null);
  await eda.dmt_EditorControl.activateDocument(TAB).catch(() => null);
  await sleep(700);
  await wipe();
  await eda.sch_Document.save();
  await sleep(1000);
  await snap('after_wipe');

  // A) T 形：一次 create 传分叉的 3 段
  let rA = null, eA = null;
  try { rA = await eda.sch_PrimitiveWire.create([[200, 300, 280, 300], [240, 300, 240, 340], [240, 340, 240, 360]], 'TESTT'); } catch (e) { eA = String(e).slice(0, 150); }
  await sleep(900);
  out.tA = { rA, eA };
  await snap('after_T');

  // B) flag + 无 net 导线
  const fB = await eda.sch_PrimitiveComponent.createNetFlag('Ground', 'GND', 500, 300, 90, false);
  await sleep(600);
  let rB = null, eB = null;
  try { rB = await eda.sch_PrimitiveWire.create([[500, 300, 580, 300]]); } catch (e) { eB = String(e).slice(0, 150); }
  await sleep(1000);
  out.fB = fB; out.wB = { rB, eB };
  await snap('after_flag_nonet');
  await eda.sch_Document.save();
  await sleep(1500);
  await snap('after_flag_nonet_save');

  // C) flag + 带 net 导线
  const fC = await eda.sch_PrimitiveComponent.createNetFlag('Ground', 'GND', 600, 400, 90, false);
  await sleep(600);
  let rC = null, eC = null;
  try { rC = await eda.sch_PrimitiveWire.create([[600, 400, 680, 400]], 'GND'); } catch (e) { eC = String(e).slice(0, 150); }
  await sleep(1000);
  out.fC = fC; out.wC = { rC, eC };
  await snap('after_flag_net');
  out.drc = await eda.sch_Drc.check(true, false, true);

  await wipe();
  await eda.sch_Document.save();
  await sleep(1200);
  await snap('final');
  out.drcFinal = await eda.sch_Drc.check(true, false, true);
} catch (e) { out.err = String((e && e.stack) || e).slice(0, 600); }
return out;
