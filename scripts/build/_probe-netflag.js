// 探针：在 P4（项目明细表）上创建 GND / +5V 网络标识，读取引脚几何与网表影响，然后删除
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const PID = '50890104b60a4ad58b9ec7504028c606';
const P4 = '0fd386047b36706a';
const out = { steps: [] };
try {
  await eda.dmt_EditorControl.openDocument(P4);
  await eda.dmt_EditorControl.waitForDocumentReady(P4 + '@' + PID, 20000).catch(() => null);
  await eda.dmt_EditorControl.activateDocument(P4 + '@' + PID).catch(() => null);
  await sleep(1200);
  const cur = await eda.dmt_Schematic.getCurrentSchematicPageInfo();
  out.cur = cur && cur.name;
  const before = (await eda.sch_PrimitiveComponent.getAll()) || [];
  out.before = before.map((c) => ({ id: c.primitiveId, type: c.getState_ComponentType && c.getState_ComponentType(), des: c.getState_Designator && c.getState_Designator(), x: c.getState_X && c.getState_X(), y: c.getState_Y && c.getState_Y() }));
  const nl0 = JSON.parse(await eda.sch_Netlist.getNetlist());
  out.nl0_keys = Object.keys(nl0.components || {}).length;
  out.nl0_gnd = null;
  for (const k of Object.keys(nl0.components || {})) { const c = nl0.components[k]; if (c.props && String(c.props.Designator || '').includes('GND')) out.nl0_gnd = k; }

  const g = await eda.sch_PrimitiveComponent.createNetFlag('Ground', 'GND', 200, 400, 0, false);
  await sleep(500);
  out.g = { id: g.primitiveId, keys: Object.keys(g).slice(0, 30) };
  for (const fn of ['getState_PrimitiveId', 'getState_ComponentType', 'getState_Designator', 'getState_Name', 'getState_X', 'getState_Y', 'getState_Rotation', 'getState_Mirror', 'getState_Net', 'getState_AddIntoBom', 'getState_AddIntoPcb', 'getState_Symbol']) {
    try { out.g[fn] = g[fn] ? g[fn]() : null; } catch (e) { out.g[fn] = 'ERR:' + String(e).slice(0, 60); }
  }
  try { out.g.pins = (await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(g.primitiveId)) || []; } catch (e) { out.g.pinsErr = String(e).slice(0, 120); }

  const p = await eda.sch_PrimitiveComponent.createNetFlag('Power', '+5V', 300, 400, 0, false);
  await sleep(500);
  out.p = { id: p.primitiveId };
  for (const fn of ['getState_ComponentType', 'getState_Designator', 'getState_Name', 'getState_X', 'getState_Y', 'getState_Rotation', 'getState_Net']) {
    try { out.p[fn] = p[fn] ? p[fn]() : null; } catch (e) { out.p[fn] = 'ERR:' + String(e).slice(0, 60); }
  }
  try { out.p.pins = (await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(p.primitiveId)) || []; } catch (e) { out.p.pinsErr = String(e).slice(0, 120); }

  const g180 = await eda.sch_PrimitiveComponent.createNetFlag('Ground', 'GND', 400, 400, 180, false);
  await sleep(500);
  out.g180 = { id: g180.primitiveId };
  try { out.g180.pins = (await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(g180.primitiveId)) || []; } catch (e) { out.g180.pinsErr = String(e).slice(0, 120); }

  await sleep(800);
  const nl1 = JSON.parse(await eda.sch_Netlist.getNetlist());
  out.nl1_keys = Object.keys(nl1.components || {}).length;
  const added = [];
  for (const k of Object.keys(nl1.components || {})) {
    if (!nl0.components[k]) {
      const c = nl1.components[k];
      added.push({ k, props: c.props, pinInfoMap: c.pinInfoMap });
    }
  }
  out.nl1_added = added;
  out.nl1_gnd = nl1.components && Object.keys(nl1.components).filter((k) => JSON.stringify(nl1.components[k]).includes('GND')).slice(0, 5);

  const drc = await eda.sch_Drc.check(true, false, true);
  out.drcN = Array.isArray(drc) ? drc.length : String(drc).slice(0, 80);
  out.drcHead = Array.isArray(drc) ? drc.slice(0, 8).map((e) => e.type + ':' + (e.rule || '')) : [];

  const del = await eda.sch_PrimitiveComponent.delete([g.primitiveId, p.primitiveId, g180.primitiveId]);
  out.del = del;
  await sleep(800);
  out.after = ((await eda.sch_PrimitiveComponent.getAll()) || []).map((c) => c.primitiveId);
  out.save = await eda.sch_Document.save().catch((e) => 'ERR ' + String(e).slice(0, 80));
} catch (e) { out.err = String((e && e.stack) || e).slice(0, 500); }
return out;
