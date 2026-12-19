const out = {};
const base = 'D:/666Workplace/uno-r3-by-openskill/';
// 1. wait canvas consistent
try { out.consistent = await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 20000 }); } catch (e) { out.consistentErr = String(e).slice(0, 200); }
// 2. netlists
try {
  const nl = await eda.sch_Netlist.getNetlist('Protel2');
  out.protelLen = nl ? nl.length : 0;
  if (nl) out.saveProtel = await eda.sys_FileSystem.saveFileToFileSystem(base + 'export/b02_netlist_protel2.txt', new Blob([nl], { type: 'text/plain;charset=utf-8' }));
} catch (e) { out.protelErr = String(e).slice(0, 300); }
try {
  const nl2 = await eda.sch_Netlist.getNetlist('JLCEDA');
  out.jlLen = nl2 ? nl2.length : 0;
  if (nl2) {
    out.saveJl = await eda.sys_FileSystem.saveFileToFileSystem(base + 'export/b02_netlist_jlceda.json', new Blob([nl2], { type: 'application/json;charset=utf-8' }));
    try {
      const j = JSON.parse(nl2);
      out.jlTopKeys = Object.keys(j);
      if (Array.isArray(j.components)) out.jlComponents = j.components.length;
      if (Array.isArray(j.nets)) out.jlNets = j.nets.length;
    } catch (e) { out.jlParseErr = String(e).slice(0, 150); }
  }
} catch (e) { out.jlErr = String(e).slice(0, 300); }
// 3. final counts from live doc
try {
  const cs = await eda.sch_PrimitiveComponent.getAll();
  const ws = await eda.sch_PrimitiveWire.getAll();
  const rs = await eda.sch_PrimitiveRectangle.getAll();
  const ts = await eda.sch_PrimitiveText.getAll();
  out.live = { components: cs.length, wires: ws.length, rects: rs.length, texts: ts.length };
} catch (e) { out.liveErr = String(e).slice(0, 200); }
// 4. save
try { out.saved = await eda.sch_Document.save(); } catch (e) { out.saveErr = String(e).slice(0, 300); }
// 5. readback DRC bool
try { out.drcPassedStrict = await eda.sch_Drc.check(true, false, false); } catch (e) { out.drcErr = String(e).slice(0, 200); }
return out;
