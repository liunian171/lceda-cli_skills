// 清空本页全部器件 / 导线 / 文本（重建前的干净起点）
const P = __CLI__.args.projectId;
const sch = await eda.dmt_Schematic.getCurrentSchematicInfo(P);
const page = await eda.dmt_Schematic.getCurrentSchematicPageInfo(P);
const base = { projectId: P, schematicUuid: sch.uuid, pageUuid: page.uuid };

const rm = { wire: 0, comp: 0, text: 0, fail: [] };

const wires = await eda.sch_PrimitiveWire.getAll(base);
for (const w of wires) {
  const id = w.getState_PrimitiveId();
  try { const r = await eda.sch_PrimitiveWire.delete(id); if (r && r.ok) rm.wire++; else rm.fail.push(['wire', id]); }
  catch (e) { rm.fail.push(['wire', id, String(e && e.message)]); }
}

const comps = await eda.sch_PrimitiveComponent.getAll('part', false);
for (const c of comps) {
  const id = c.getState_PrimitiveId();
  try { const r = await eda.sch_PrimitiveComponent.delete(id); if (r && r.ok) rm.comp++; else rm.fail.push(['comp', id]); }
  catch (e) { rm.fail.push(['comp', id, String(e && e.message)]); }
}

const texts = await eda.sch_PrimitiveText.getAll(base);
for (const t of texts) {
  const id = t.getState_PrimitiveId();
  try { const r = await eda.sch_PrimitiveText.delete(id); if (r && r.ok) rm.text++; else rm.fail.push(['text', id]); }
  catch (e) { rm.fail.push(['text', id, String(e && e.message)]); }
}

await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);
await eda.sch_SourceDocument.waitForPersistReady().catch(() => null);

const left = {
  wire: (await eda.sch_PrimitiveWire.getAll(base)).length,
  comp: (await eda.sch_PrimitiveComponent.getAll('part', false)).length,
  text: (await eda.sch_PrimitiveText.getAll(base)).length,
};
return { removed: rm, left };
