// 只读探针：测试 sch_PrimitiveComponent.modify({rotation}) 语义（R5 on P2），读回引脚/属性位置后还原
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const UUID = '0603b73e03590200';
const PID = '50890104b60a4ad58b9ec7504028c606';
const REF = 'R5';
const out = { steps: [] };
async function readAll(tag) {
  const cs = (await eda.sch_PrimitiveComponent.getAll()) || [];
  const c = cs.find((x) => { try { return x.getState_Designator() === REF; } catch (e) { return false; } });
  if (!c) throw new Error('no comp ' + REF);
  const id = c.primitiveId;
  let ps = [];
  try { ps = (await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(id)) || []; } catch (e) {}
  const attrs = (await eda.sch_PrimitiveAttribute.getAll()) || [];
  const la = attrs.filter((a) => a.parentPrimitiveId === id).map((a) => ({ key: a.key, val: String(a.value), x: a.x, y: a.y, rot: a.rotation, vis: a.valueVisible }));
  let rot = null, x = null, y = null;
  try { rot = c.getState_Rotation(); x = c.getState_X(); y = c.getState_Y(); } catch (e) {}
  out.steps.push({ tag, id, rot, x, y, pins: ps.map((p) => ({ n: String(p.pinNumber ?? p.number ?? ''), x: p.x, y: p.y })), attrs: la });
}
try {
  const tab = UUID + '@' + PID;
  await eda.dmt_EditorControl.openDocument(UUID);
  await eda.dmt_EditorControl.waitForDocumentReady(tab, 20000).catch(() => null);
  await eda.dmt_EditorControl.activateDocument(tab).catch(() => null);
  await sleep(1000);
  await readAll('before');
  const cs = (await eda.sch_PrimitiveComponent.getAll()) || [];
  const c = cs.find((x) => { try { return x.getState_Designator() === REF; } catch (e) { return false; } });
  const id = c.primitiveId;
  out.mod1 = await eda.sch_PrimitiveComponent.modify(id, { rotation: 180 });
  await sleep(1200);
  await readAll('after180');
  out.mod2 = await eda.sch_PrimitiveComponent.modify(id, { rotation: 0 });
  await sleep(1200);
  await readAll('after0');
  out.save = await eda.sch_Document.save().catch((e) => 'ERR ' + String(e).slice(0, 80));
} catch (e) { out.err = String((e && e.stack) || e).slice(0, 500); }
return out;
