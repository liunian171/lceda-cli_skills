const PID = '50890104b60a4ad58b9ec7504028c606';
const PAGE = '1ea7c759aced6d86';
const out = {};
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
try {
  out.ready0 = await eda.dmt_Project.getReadyState().catch((e) => String(e).slice(0, 100));
  out.open = await eda.dmt_Project.openProject(PID);
  await sleep(2500);
  const info = await eda.dmt_Project.getCurrentProjectInfo().catch((e) => null);
  out.proj = info && info.uuid ? info.friendlyName : String(info).slice(0, 100);
  out.tab = await eda.dmt_EditorControl.openDocument(PAGE).catch((e) => 'ERR ' + String(e).slice(0, 150));
  out.ready = await eda.dmt_EditorControl.waitForDocumentReady(PAGE, 30000).catch((e) => 'ERR ' + String(e).slice(0, 120));
  await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);
  const comps = (await eda.sch_PrimitiveComponent.getAll().catch(() => [])) || [];
  const wires = (await eda.sch_PrimitiveWire.getAll().catch(() => [])) || [];
  out.comps = comps.length;
  out.wires = wires.length;
  try {
    const r = await eda.sch_Drc.check(true, false, true);
    out.drcN = Array.isArray(r) ? r.length : null;
    out.drc = Array.isArray(r) ? r.slice(0, 5).map((e) => e.rule || e.type) : r;
  } catch (e) { out.drcErr = String(e).slice(0, 150); }
  try {
    const raw = await eda.sch_Netlist.getNetlist();
    const nl = JSON.parse(raw);
    let conns = 0;
    const nets = new Set();
    for (const k in nl.components) for (const p in (nl.components[k].pinInfoMap || {})) {
      const nn = nl.components[k].pinInfoMap[p].net;
      if (nn) { conns++; nets.add(nn); }
    }
    out.nets = nets.size;
    out.conns = conns;
  } catch (e) { out.netErr = String(e).slice(0, 150); }
} catch (e) { out.err = String(e).slice(0, 300); }
return out;
