// 清空本图页所有导线（保留器件与 NC 标识），用于按新桩长重画
const PID = '50890104b60a4ad58b9ec7504028c606';
const base = { projectId: PID, schematicName: 'Schematic1', pageName: 'P1' };
const out = { tag: 'resetWires', removed: 0, fail: [] };
const wires = await eda.sch_PrimitiveWire.getAll();
for (const w of wires) {
  const r = await eda.sch_SourcePrimitiveWire.remove({ ...base, primitiveId: w.getState_PrimitiveId() });
  if (r.ok) out.removed++; else out.fail.push([w.getState_PrimitiveId(), r.error.code]);
}
await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);
await eda.sch_SourceDocument.waitForPersistReady().catch(() => null);
out.remain = (await eda.sch_PrimitiveWire.getAll()).length;
out.comps = (await eda.sch_PrimitiveComponent.getAll()).length;
return out;
