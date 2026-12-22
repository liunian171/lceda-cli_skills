/**
 * ESP32-C3 Blue Pill-like PCB — G4a apply (idempotent)
 * 由 placement-plan v0.1 落地：4 层、25.4×53.0mm 板框、4×M2 NPTH、26 器件仅摆放（不布线）。
 * 前置：原理图变更已导入，PCB 有且仅有 26 个器件，没有板框/独立焊盘/走线。
 * 用法：lceda-pro invoke --session <user-gui-sid> --code-file scripts/build/esp32c3-pcb-g4a-apply.js
 */
const MM = 39.37007874015748;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const mm = (v) => +(v * MM).toFixed(4);
const out = { ok: false, plan: 'g4a-v0.1', units: 'mm', board: { width: 25.4, height: 53.0 }, changes: {} };

const placements = [
  ['U1', 12.7, 45.9, 0], ['J1', 12.7, 3.65, 0], ['J2', 5.08, 25.0, 90], ['J3', 20.32, 27.3, 90],
  ['SW1', 8.0, 9.8, 0], ['SW2', 16.6, 9.8, 180], ['R1', 6.3, 4.4, 90], ['R2', 19.1, 4.4, 90],
  ['R5', 7.5, 15.2, 0], ['LED1', 10.2, 15.2, 180], ['R6', 7.5, 18.4, 0], ['LED2', 10.2, 18.4, 0],
  ['R7', 7.5, 21.1, 0], ['C7', 10.2, 21.1, 0], ['R8', 7.5, 23.8, 0], ['R9', 10.2, 23.8, 0],
  ['R10', 12.9, 23.8, 0], ['U2', 12.7, 29.0, 0], ['C2', 7.2, 29.0, 270], ['C4', 7.2, 32.0, 270],
  ['C3', 17.8, 30.6, 270], ['C1', 17.9, 33.8, 270], ['R4', 23.75, 43.8, 90], ['R3', 23.75, 46.7, 90],
  ['C5', 1.5, 45.5, 270], ['C6', 1.5, 50.0, 270],
];
const holes = [
  ['H1', 2.2, 4.0], ['H2', 23.2, 4.0], ['H3', 2.2, 36.0], ['H4', 23.2, 36.0],
];

try {
  const info = await eda.dmt_Project.getCurrentProjectInfo();
  if (String(info.uuid) !== 'dad59a994a48f87cea7094578c647cf351858a20a64bc0af1e9ed17b89a035b4') {
    throw new Error('PROJECT_MISMATCH ' + String(info.uuid));
  }
  const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
  if (!doc || doc.documentType !== 3 || String(doc.uuid) !== '4945e25ee5f84cd8') {
    throw new Error('NOT_ACTIVE_PCB ' + JSON.stringify(doc));
  }
  let comps = await eda.pcb_PrimitiveComponent.getAll();
  if (comps.length !== 26) throw new Error('EXPECTED_26_COMPONENTS_GOT_' + comps.length);

  // 1) 4-layer stackup
  let layers = (await eda.pcb_Layer.getAllLayers()).filter((l) => l.type === 'SIGNAL' && l.layerStatus === 1);
  out.changes.layersBefore = layers.map((l) => ({ id: l.id, name: l.name }));
  if (layers.length !== 4) {
    const setRes = await eda.pcb_Layer.setTheNumberOfCopperLayers(4);
    out.changes.setFourLayers = setRes;
    await sleep(1200);
    layers = (await eda.pcb_Layer.getAllLayers()).filter((l) => l.type === 'SIGNAL' && l.layerStatus === 1);
  }
  out.layersAfter = layers.map((l) => ({ id: l.id, name: l.name }));
  if (layers.length !== 4 || !layers.some((l) => l.id === 15) || !layers.some((l) => l.id === 16)) {
    throw new Error('FOUR_LAYER_SETUP_FAILED');
  }

  // 2) Board outline: 25.4×53.0 mm, top-left (0,53mm), layer 11
  let polys = await eda.pcb_PrimitivePolyline.getAll();
  const boardPolys = polys.filter((p) => p.getState_Layer() === 11);
  if (boardPolys.length === 0) {
    const poly = eda.pcb_MathPolygon.createPolygon(['R', mm(0), mm(53.0), mm(25.4), mm(53.0), 0, 0]);
    if (!poly) throw new Error('OUTLINE_POLYGON_FAILED');
    const obj = await eda.pcb_PrimitivePolyline.create('', 11, poly, 6, false);
    out.changes.outline = { id: obj.getState_PrimitiveId(), layer: obj.getState_Layer(), width: obj.getState_LineWidth() };
  } else {
    out.changes.outline = { reused: boardPolys.map((p) => p.getState_PrimitiveId()) };
  }
  // Mechanical reference outlines (layer 14): module 18×20mm and antenna overhang 18×6mm.
  // These are documentation geometry for review; they are not copper, not a DRC keepout primitive.
  const mechPolys = polys.filter((p) => p.getState_Layer() === 14);
  if (mechPolys.length === 0) {
    out.changes.mechanical = [];
    const moduleRect = eda.pcb_MathPolygon.createPolygon(['R', mm(3.7), mm(59.0), mm(18.0), mm(20.0), 0, 0]);
    out.changes.mechanical.push({ name: 'module_body_18x20', id: (await eda.pcb_PrimitivePolyline.create('', 14, moduleRect, 4, false)).getState_PrimitiveId() });
    const antennaRect = eda.pcb_MathPolygon.createPolygon(['R', mm(3.7), mm(59.0), mm(18.0), mm(6.0), 0, 0]);
    out.changes.mechanical.push({ name: 'antenna_area_18x6', id: (await eda.pcb_PrimitivePolyline.create('', 14, antennaRect, 4, false)).getState_PrimitiveId() });
  } else {
    out.changes.mechanical = { reused: mechPolys.map((p) => p.getState_PrimitiveId()) };
  }
  await sleep(700);

  // 3) 4 NPTH mounting holes (M2 clearance 2.2 mm), layer 12, no copper net
  // pcb_PrimitivePad.getAll() includes both free pads and pads owned by components.
  // Our free mounting holes are identified by pad numbers H1..H4 on Multi-Layer (12).
  let allPads = await eda.pcb_PrimitivePad.getAll();
  const holeNames = new Set(holes.map((h) => h[0]));
  const isHolePad = (p) => p.getState_Layer() === 12 && holeNames.has(String(p.getState_PadNumber()));
  const holePadsBefore = allPads.filter(isHolePad);
  out.changes.holePadsBefore = holePadsBefore.length;
  const existingHoles = new Map(holePadsBefore.map((p) => [String(p.getState_PadNumber()), p]));
  out.changes.holes = [];
  for (const [name, x, y] of holes) {
    if (existingHoles.has(name)) {
      out.changes.holes.push({ name, reused: existingHoles.get(name).getState_PrimitiveId() });
      continue;
    }
    const d = mm(2.2);
    const p = await eda.pcb_PrimitivePad.create(
      12, name, mm(x), mm(y), 0, ['ELLIPSE', d, d], '', ['ROUND', d],
      0, 0, 0, false, 0, null, null, null, true
    );
    out.changes.holes.push({ name, id: p.getState_PrimitiveId(), x: p.getState_X(), y: p.getState_Y() });
  }
  await sleep(700);

  // 4) Move/rotate components only; no routing.
  const byRef = new Map(comps.map((c) => [c.getState_Designator(), c]));
  out.changes.moved = [];
  for (const [ref, x, y, rot] of placements) {
    const c = byRef.get(ref);
    if (!c) throw new Error('MISSING_COMPONENT_' + ref);
    const id = c.getState_PrimitiveId();
    await eda.pcb_PrimitiveComponent.modify(id, { x: mm(x), y: mm(y), rotation: rot });
    out.changes.moved.push({ ref, x: mm(x), y: mm(y), rot });
    await sleep(60);
  }
  await sleep(1200);

  // 5) Save + readback
  const saved = await eda.pcb_Document.save();
  await sleep(1800);
  comps = await eda.pcb_PrimitiveComponent.getAll();
  const readback = comps.map((c) => ({
    ref: c.getState_Designator(), x: c.getState_X(), y: c.getState_Y(), rot: c.getState_Rotation(),
    layer: c.getState_Layer(), id: c.getState_PrimitiveId(),
  })).sort((a, b) => String(a.ref).localeCompare(String(b.ref), 'en', { numeric: true }));
  const expected = new Map(placements.map(([ref, x, y, rot]) => [ref, { x: mm(x), y: mm(y), rot }]));
  out.readbackMismatches = readback.filter((r) => {
    const e = expected.get(r.ref);
    return !e || Math.abs(r.x - e.x) > 0.02 || Math.abs(r.y - e.y) > 0.02 || ((r.rot % 360) !== e.rot);
  });
  out.saved = saved;
  out.componentCount = comps.length;
  const finalPolys = await eda.pcb_PrimitivePolyline.getAll();
  out.outlineCount = finalPolys.filter((p) => p.getState_Layer() === 11).length;
  out.mechanicalCount = finalPolys.filter((p) => p.getState_Layer() === 14).length;
  out.freePadCount = (await eda.pcb_PrimitivePad.getAll()).filter(isHolePad).length;
  out.readback = readback;
  out.ok = out.readbackMismatches.length === 0 && comps.length === 26 && out.outlineCount === 1 && out.mechanicalCount === 2 && out.freePadCount === 4;
} catch (e) {
  out.ok = false;
  out.error = String((e && e.stack) || e);
}
return out;
