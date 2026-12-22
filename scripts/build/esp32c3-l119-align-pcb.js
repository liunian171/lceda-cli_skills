/*
 * L-119 / P-107 布局中心轴对齐（仅摆放，不新增任何布线/过孔/铺铜/文字）。
 * - R9.x -> 23.95：与 R3/R4 同一右侧竖向电阻列（pad-envelope 中心共用 x）。
 * - F1.y -> 24.35：与 D7 同一水平功率路径中心线（pad-envelope 中心共用 y）。
 * 幂等：已到位则不再 modify。调用：python scripts/build/esp32c3_invoke.py --session <id> --js ... --out <json>
 */
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const MM = 39.37007874;
  const PCB = '4945e25ee5f84cd8';
  const targets = { R9: { x: 23.95 }, F1: { y: 24.35 } };
  const t = await eda.dmt_EditorControl.openDocument(PCB);
  await eda.dmt_EditorControl.waitForDocumentReady(t, 18000);
  await eda.dmt_EditorControl.activateDocument(t);
  await sleep(650);
  const before = { lines: (await eda.pcb_PrimitiveLine.getAll()).length, arcs: (await eda.pcb_PrimitiveArc.getAll()).length, vias: (await eda.pcb_PrimitiveVia.getAll()).length, pours: (await eda.pcb_PrimitivePour.getAll()).length, strings: (await eda.pcb_PrimitiveString.getAll()).length };
  if (before.lines || before.arcs || before.vias || before.pours || before.strings) throw new Error('L-119 is layout-only; expected cleared routing/pours/strings: ' + JSON.stringify(before));
  const cs = await eda.pcb_PrimitiveComponent.getAll();
  if (cs.length !== 36) throw new Error('expected 36 components, got ' + cs.length);
  const changes = [];
  for (const [ref, delta] of Object.entries(targets)) {
    const c = cs.find((z) => z.getState_Designator() === ref);
    if (!c) throw new Error('missing ' + ref);
    if (c.getState_Layer() !== 1) throw new Error(ref + ' not Top');
    const x = c.getState_X() / MM, y = c.getState_Y() / MM;
    const nx = delta.x ?? x, ny = delta.y ?? y;
    if (Math.abs(nx - x) > 0.0005 || Math.abs(ny - y) > 0.0005) {
      await eda.pcb_PrimitiveComponent.modify(c.getState_PrimitiveId(), { x: nx * MM, y: ny * MM });
      changes.push({ ref, from: [x, y], to: [nx, ny] });
      await sleep(250);
    }
  }
  await sleep(500);
  const saved = !!(await eda.pcb_Document.save());
  const after = [];
  for (const z of await eda.pcb_PrimitiveComponent.getAll()) {
    const ref = z.getState_Designator();
    if (ref === 'R3' || ref === 'R4' || ref === 'R9' || ref === 'F1' || ref === 'D7') after.push({ ref, x: z.getState_X() / MM, y: z.getState_Y() / MM, rot: z.getState_Rotation(), layer: z.getState_Layer() });
  }
  return { ok: saved, changes, before, after, saved };
