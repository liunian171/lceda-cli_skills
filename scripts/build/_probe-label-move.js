// 探针：P1 上移动一个自动生成的 Name 标签，确认 modify({x,y}) 是否生效、netMap/DRC 是否仍稳
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const PID = '50890104b60a4ad58b9ec7504028c606';
const P1 = '1ea7c759aced6d86';
const out = {};
const nm = async () => {
  const raw = await eda.sch_Netlist.getNetlist();
  const nl = typeof raw === 'string' && raw.length ? JSON.parse(raw) : { components: {} };
  const m = {};
  for (const k of Object.keys(nl.components || {})) {
    const c = nl.components[k];
    const des = (c.props && c.props.Designator) || k;
    for (const [pin, info] of Object.entries(c.pinInfoMap || {})) {
      const net = (info || {}).net;
      if (!net) continue;
      (m[net] = m[net] || []).push(des + '.' + String((info || {}).number ?? pin));
    }
  }
  for (const n of Object.keys(m)) m[n].sort();
  return m;
};
try {
  await eda.dmt_EditorControl.openDocument(P1);
  await eda.dmt_EditorControl.waitForDocumentReady(P1 + '@' + PID, 20000).catch(() => null);
  await eda.dmt_EditorControl.activateDocument(P1 + '@' + PID).catch(() => null);
  await sleep(800);
  const cur = await eda.dmt_Schematic.getCurrentSchematicPageInfo();
  out.page = cur && cur.name;
  const before = await nm();
  out.netBefore = Object.keys(before).length + '/' + Object.values(before).reduce((s, x) => s + x.length, 0);
  const all = (await eda.sch_PrimitiveAttribute.getAll()) || [];
  const labels = [];
  for (const a of all) {
    let key = null, val = null, x = null, y = null, rot = null, vis = null, pid = null;
    try { key = a.getState_Key(); } catch (e) {}
    try { val = a.getState_Value(); } catch (e) {}
    try { x = a.getState_X(); } catch (e) {}
    try { y = a.getState_Y(); } catch (e) {}
    try { rot = a.getState_Rotation(); } catch (e) {}
    try { vis = a.getState_ValueVisible(); } catch (e) {}
    try { pid = a.getState_ParentPrimitiveId(); } catch (e) {}
    if (key === 'Name' && val && !String(val).startsWith('=')) {
      labels.push({ id: a.getState_PrimitiveId ? a.getState_PrimitiveId() : a.primitiveId, val: String(val), x, y, rot, vis, pid });
    }
  }
  out.labelsBefore = labels;
  // 选第一个 DTR 标签移动
  const t = labels.find((l) => l.val === 'DTR') || labels[0];
  out.pick = t;
  if (t) {
    out.modRet = await eda.sch_PrimitiveAttribute.modify(t.id, { x: t.x - 20, y: t.y });
    await sleep(600);
    const all2 = (await eda.sch_PrimitiveAttribute.getAll()) || [];
    const found = all2.find((a) => (a.getState_PrimitiveId ? a.getState_PrimitiveId() : a.primitiveId) === t.id);
    if (found) {
      out.afterXY = [found.getState_X(), found.getState_Y()];
      out.afterRot = found.getState_Rotation();
      out.afterVis = found.getState_ValueVisible();
      out.afterParent = found.getState_ParentPrimitiveId();
    }
    out.save = await eda.sch_Document.save().catch((e) => 'ERR ' + String(e).slice(0, 80));
    await sleep(500);
    const after = await nm();
    out.netAfter = Object.keys(after).length + '/' + Object.values(after).reduce((s, x) => s + x.length, 0);
    out.netDiff = JSON.stringify(before) === JSON.stringify(after) ? 'SAME' : 'DIFF';
    const drc = await eda.sch_Drc.check(true, false, true).catch((e) => 'ERR ' + String(e).slice(0, 80));
    out.drcN = Array.isArray(drc) ? drc.length : String(drc).slice(0, 80);
    out.drcHead = Array.isArray(drc) ? drc.slice(0, 5).map((e) => e.type + ':' + (e.rule || '')) : [];
  }
} catch (e) { out.err = String((e && e.stack) || e).slice(0, 500); }
return out;
