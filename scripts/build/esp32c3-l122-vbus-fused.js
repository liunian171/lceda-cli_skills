/*
 * L-122 power entry (first link): VBUS_FUSED F1.2 -> D7.2 on Top, straight horizontal thick trace.
 * Both pads are centre-aligned at y=24.351mm (P-09). Width 0.50mm for the fused VBUS path.
 * Straight segment needs no arc. Idempotent for this net only; preserves USB copper.
 */
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const MM = 39.37007874;
const PCB = '4945e25ee5f84cd8';
const NET = 'VBUS_FUSED';
const R = { net: NET, layer: 1, w: 0.50, a: [9.901, 24.351], b: [12.266, 24.351] };
const errors = [];
if (Math.abs(R.a[1] - R.b[1]) > 1e-9) errors.push('not horizontal center aligned');
if (!(R.w >= 0.254 && R.w <= 2.54)) errors.push('width outside DRC track range');
if (errors.length) return { ok: false, stage: 'precreate_assert', errors };
const t = await eda.dmt_EditorControl.openDocument(PCB);
await eda.dmt_EditorControl.waitForDocumentReady(t, 18000);
await eda.dmt_EditorControl.activateDocument(t);
await sleep(650);
const cs = await eda.pcb_PrimitiveComponent.getAll();
if (cs.length !== 36 || cs.some((c) => c.getState_Layer() !== 1)) throw new Error('expected 36 Top-only components');
const snapBefore = {
  lines: (await eda.pcb_PrimitiveLine.getAll()).length,
  arcs: (await eda.pcb_PrimitiveArc.getAll()).length,
  vias: (await eda.pcb_PrimitiveVia.getAll()).length,
};
const ownL = (await eda.pcb_PrimitiveLine.getAll()).filter((x) => x.getState_Net() === NET);
for (const p of ownL) await eda.pcb_PrimitiveLine.delete([p.getState_PrimitiveId()]);
if (ownL.length) await sleep(700);
const o = await eda.pcb_PrimitiveLine.create(NET, R.layer, R.a[0] * MM, R.a[1] * MM, R.b[0] * MM, R.b[1] * MM, R.w * MM, false);
await sleep(800);
const saved = !!(await eda.pcb_Document.save());
await sleep(700);
return {
  ok: saved, saved, id: o.getState_PrimitiveId(), route: R, removed: ownL.length,
  countsBefore: snapBefore,
  countsAfter: { lines: (await eda.pcb_PrimitiveLine.getAll()).length, arcs: (await eda.pcb_PrimitiveArc.getAll()).length, vias: (await eda.pcb_PrimitiveVia.getAll()).length },
};
