// 清理 P4 上探针残留的 netflag（逐 id 删除）
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const PID = '50890104b60a4ad58b9ec7504028c606';
const P4 = '0fd386047b36706a';
const out = { steps: [] };
try {
  await eda.dmt_EditorControl.openDocument(P4);
  await eda.dmt_EditorControl.waitForDocumentReady(P4 + '@' + PID, 20000).catch(() => null);
  await eda.dmt_EditorControl.activateDocument(P4 + '@' + PID).catch(() => null);
  await sleep(1200);
  let cs = (await eda.sch_PrimitiveComponent.getAll()) || [];
  out.before = cs.map((c) => ({ id: c.primitiveId, type: c.getState_ComponentType && c.getState_ComponentType(), des: c.getState_Designator && c.getState_Designator(), name: c.getState_Name && c.getState_Name() }));
  for (const c of cs) {
    let tp = null; try { tp = c.getState_ComponentType(); } catch (e) {}
    if (tp === 'netflag') {
      let r = await eda.sch_PrimitiveComponent.delete(c.primitiveId).catch((e) => 'ERR ' + String(e).slice(0, 100));
      out.steps.push({ id: c.primitiveId, del: r });
      await sleep(400);
    }
  }
  await sleep(800);
  cs = (await eda.sch_PrimitiveComponent.getAll()) || [];
  out.after = cs.map((c) => ({ id: c.primitiveId, type: c.getState_ComponentType && c.getState_ComponentType(), name: c.getState_Name && c.getState_Name() }));
  out.save = await eda.sch_Document.save().catch((e) => 'ERR ' + String(e).slice(0, 80));
  const drc = await eda.sch_Drc.check(true, false, true);
  out.drcN = Array.isArray(drc) ? drc.length : String(drc).slice(0, 80);
  out.drcHead = Array.isArray(drc) ? drc.slice(0, 12).map((e) => e.type + ':' + (e.rule || '')) : [];
} catch (e) { out.err = String((e && e.stack) || e).slice(0, 400); }
return out;
