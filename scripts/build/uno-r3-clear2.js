// 清空本页全部导线 / 器件 / 文本（走已验证的 Source remove 路径）
const PID = '50890104b60a4ad58b9ec7504028c606';
const base = { projectId: PID, schematicName: 'Schematic1', pageName: 'P1' };
const out = { tag: 'clear', wire: 0, comp: 0, text: 0, fails: [] };

const wires = await eda.sch_PrimitiveWire.getAll();
for (const w of wires) {
  const r = await eda.sch_SourcePrimitiveWire.remove({ ...base, primitiveId: w.getState_PrimitiveId() });
  if (r.ok) out.wire++; else out.fails.push(['wire', r.error && r.error.code]);
}

const comps = await eda.sch_PrimitiveComponent.getAll();
for (const c of comps) {
  const r = await eda.sch_SourcePrimitiveComponent.remove({ ...base, primitiveId: c.getState_PrimitiveId() });
  if (r.ok) out.comp++; else out.fails.push(['comp', r.error && r.error.code]);
}

const texts = await eda.sch_PrimitiveText.getAll();
for (const t of texts) {
  try {
    const r = await eda.sch_SourcePrimitiveText.remove({ ...base, primitiveId: t.getState_PrimitiveId() });
    if (r && r.ok) out.text++; else out.fails.push(['text', r && r.error && r.error.code]);
  } catch (e) { out.fails.push(['text', String(e && e.message)]); }
}

await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);
await eda.sch_SourceDocument.waitForPersistReady().catch(() => null);
out.left = {
  wire: (await eda.sch_PrimitiveWire.getAll()).length,
  comp: (await eda.sch_PrimitiveComponent.getAll()).length,
  text: (await eda.sch_PrimitiveText.getAll()).length,
};
out.fails = out.fails.slice(0, 6);
return out;
