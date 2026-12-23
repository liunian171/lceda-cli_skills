// Read-only query on a disposable copy of the Liangshan Pi development-board project.
// No save/modify API is called. The original project is never opened here.
const out = { ok: false, project: null, pcb: null, drc: null, errors: [] };
try {
  const info = await eda.dmt_Project.getCurrentProjectInfo();
  out.project = {
    name: info.name,
    uuid: info.uuid,
    version: info.version || null,
    data: info.data,
  };
  const doc = await eda.dmt_EditorControl.openDocument('ec385364f37c4c14b31eaa17f7bc5452');
  const ready = await eda.dmt_EditorControl.waitForDocumentReady(doc, 20000);
  await eda.dmt_EditorControl.activateDocument(doc);
  await new Promise((r) => setTimeout(r, 800));
  const counts = {};
  const names = [
    'Component', 'Pad', 'Line', 'Arc', 'Via', 'Pour', 'Polyline',
    'Fill', 'Region', 'String', 'Dimension', 'Attribute', 'Image',
  ];
  for (const n of names) {
    try {
      const api = eda['pcb_Primitive' + n];
      counts[n] = api && typeof api.getAll === 'function' ? (await api.getAll()).length : null;
    } catch (e) {
      counts[n] = 'ERR ' + (e && e.message ? e.message : String(e));
    }
  }
  let stackup = null;
  try { stackup = await eda.pcb_Layer.getStackup(); } catch (e) { out.errors.push('stackup: ' + String(e)); }
  let layers = null;
  try {
    layers = (await eda.pcb_Layer.getAllLayers())
      .filter((l) => l.use && ['TOP', 'BOTTOM', 'PLANE', 'SIGNAL'].includes(l.type))
      .map((l) => ({ id: l.id || l.layerId, name: l.name, type: l.type, use: l.use, layerStatus: l.layerStatus }));
  } catch (e) { out.errors.push('layers: ' + String(e)); }
  let pairs = null;
  try { pairs = await eda.pcb_Drc.getAllDifferentialPairs(); } catch (e) { out.errors.push('pairs: ' + String(e)); }
  let ruleName = null;
  try { ruleName = await eda.pcb_Drc.getCurrentRuleConfigurationName(); } catch (e) { out.errors.push('ruleName: ' + String(e)); }
  let dl = null;
  for (const n of ['USB_D+', 'USB_D-']) {
    try { dl = dl || {}; dl[n] = (await eda.pcb_Net.getNetLength(n)) * 0.0254; } catch (e) { out.errors.push('netlength ' + n + ': ' + String(e)); }
  }
  const drc = await eda.pcb_Drc.check(true, false, true);
  out.drc = drc;
  out.pcb = {
    docReady: ready, documentId: doc, counts, stackup, layers, ruleName,
    differentialPairs: pairs, usbLengthsMm: dl,
    drcResult: await eda.pcb_Drc.getDrcResult().catch((e) => ({ error: String(e) })),
  };
  out.ok = true;
} catch (e) {
  out.errors.push(String(e && e.stack ? e.stack : e));
}
return out;
