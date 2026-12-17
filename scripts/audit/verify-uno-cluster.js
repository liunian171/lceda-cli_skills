// 独立新会话复核：UNO R3 元件簇整理落盘（P57 验收法）
// 用法：新开 headless 会话后 --code-file scripts/audit/verify-uno-cluster.js
const PID = '50890104b60a4ad58b9ec7504028c606';
const PAGE = '1ea7c759aced6d86';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const out = {};
try {
  out.ready0 = await eda.dmt_Project.getReadyState().catch((e) => String(e).slice(0, 80));
  out.open = await eda.dmt_Project.openProject(PID).catch((e) => 'ERR ' + String(e).slice(0, 120));
  await sleep(2500);
  const info = await eda.dmt_Project.getCurrentProjectInfo().catch(() => null);
  out.proj = info && info.friendlyName ? info.friendlyName : String(info).slice(0, 80);
  out.tab = await eda.dmt_EditorControl.openDocument(PAGE).catch((e) => 'ERR ' + String(e).slice(0, 120));
  out.ready = await eda.dmt_EditorControl.waitForDocumentReady(PAGE, 30000).catch((e) => 'ERR ' + String(e).slice(0, 120));
  await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);
  const comps = (await eda.sch_PrimitiveComponent.getAll().catch(() => [])) || [];
  const wires = (await eda.sch_PrimitiveWire.getAll().catch(() => [])) || [];
  const rects = (await eda.sch_PrimitiveRectangle.getAll().catch(() => [])) || [];
  const texts = (await eda.sch_PrimitiveText.getAll().catch(() => [])) || [];
  out.comps = comps.length;
  out.wires = wires.length;
  out.rects = rects.length;
  out.rectInfo = rects.map((r) => ({ id: r.primitiveId, x: r.topLeftX ?? r.x, y: r.topLeftY ?? r.y, w: r.width, h: r.height, color: r.color }));
  out.texts = texts.length;
  out.textInfo = texts.map((t) => ({ id: t.primitiveId, c: t.content, x: t.x, y: t.y })).sort((a, b) => a.c.localeCompare(b.c));
  const r = await eda.sch_Drc.check(true, false, true).catch((e) => 'ERR ' + String(e).slice(0, 80));
  out.drcN = Array.isArray(r) ? r.length : String(r).slice(0, 80);
  out.drc = Array.isArray(r) ? r.slice(0, 4).map((e) => e.type + ':' + (e.rule || '')) : [];
  const nl = JSON.parse(await eda.sch_Netlist.getNetlist());
  const netMap = {};
  for (const k in nl.components) {
    const c = nl.components[k];
    const des = (c.props && c.props.Designator) || k;
    const pins = c.pinInfoMap || {};
    for (const p in pins) {
      const info2 = pins[p] || {};
      if (!info2.net) continue;
      (netMap[info2.net] = netMap[info2.net] || []).push(des + '.' + (info2.number ?? p));
    }
  }
  for (const n in netMap) netMap[n].sort();
  out.netMap = netMap;
  out.nets = Object.keys(netMap).length;
  out.conns = Object.values(netMap).reduce((s, x) => s + x.length, 0);
} catch (e) { out.err = String(e && e.stack || e).slice(0, 400); }
return out;
