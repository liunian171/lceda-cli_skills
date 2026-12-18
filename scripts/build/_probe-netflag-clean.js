// 清理：逐个删除 P4 上所有 componentType=netflag 的组件
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const PID = '50890104b60a4ad58b9ec7504028c606';
const P4 = '0fd386047b36706a';
const out = {};
try {
  await eda.dmt_EditorControl.openDocument(P4);
  await eda.dmt_EditorControl.waitForDocumentReady(P4 + '@' + PID, 20000).catch(() => null);
  await eda.dmt_EditorControl.activateDocument(P4 + '@' + PID).catch(() => null);
  await sleep(800);
  const all = ((await eda.sch_PrimitiveComponent.getAll()) || []);
  out.before = all.map((c) => c.primitiveId + ':' + (c.getState_ComponentType && c.getState_ComponentType()));
  out.del = [];
  for (const c of all) {
    const t = c.getState_ComponentType && c.getState_ComponentType();
    if (t === 'netflag') {
      out.del.push([c.primitiveId, await eda.sch_PrimitiveComponent.delete(c.primitiveId)]);
      await sleep(200);
    }
  }
  await sleep(800);
  out.after = ((await eda.sch_PrimitiveComponent.getAll()) || []).map((c) => c.primitiveId);
  out.save = await eda.sch_Document.save().catch((e) => 'ERR ' + String(e).slice(0, 80));
} catch (e) { out.err = String((e && e.stack) || e).slice(0, 500); }
return out;
