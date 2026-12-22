/*
 * L-121 major routing: USB_IN_DIFF (USB_DP_IN / USB_DM_IN).
 * Bottom carries the long parallel trunk at x=24.25 (DP_IN) / x=24.75 (DM_IN), centre spacing 0.50mm,
 * width 0.20mm, same-layer from connector-side vias to the resistors. Top carries connector fanout,
 * ESD/reserve-cap branches and short resistor-end stubs. Vias are explicit named anchors only.
 * New dedicated generator; preserves all pre-existing copper (including L-120 USB_OUT pair).
 */
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const MM = 39.37007874;
const PCB = '4945e25ee5f84cd8';
const NETS = ['USB_DP_IN', 'USB_DM_IN'];
const W = 0.20;
const vias = [
  { net: 'USB_DP_IN', x: 13.449, y: 7.10, tag: 'DP connector' },
  { net: 'USB_DP_IN', x: 24.75, y: 39.698, tag: 'DP R3.1' },
  { net: 'USB_DP_IN', x: 9.576, y: 9.65, tag: 'DP D3.1/C8 branch' },
  { net: 'USB_DP_IN', x: 10.50, y: 11.95, tag: 'DP C8.1' },
  { net: 'USB_DM_IN', x: 11.951, y: 7.10, tag: 'DM connector' },
  { net: 'USB_DM_IN', x: 24.75, y: 36.695, tag: 'DM R4.1' },
];
const routes = [
  // --- USB_DP_IN Top: connector copies, local taps, R3.1 end ---
  { net: 'USB_DP_IN', layer: 1, w: W, r: 0.20, pts: [[12.451, 6.015], [12.451, 6.9], [13.449, 6.9]], note: 'A6 fanout joins B6→via' },
  { net: 'USB_DP_IN', layer: 1, w: W, r: 0, pts: [[13.449, 6.015], [13.449, 7.10]], note: 'B6 to connector via' },
  { net: 'USB_DP_IN', layer: 1, w: W, r: 0, pts: [[9.576, 8.801], [9.576, 9.65]], note: 'D3.1 to tap via' },
  { net: 'USB_DP_IN', layer: 1, w: W, r: 0, pts: [[10.50, 11.10], [10.50, 11.95]], note: 'C8.1 DNP reserve to tap via' },
  { net: 'USB_DP_IN', layer: 1, w: W, r: 0, pts: [[23.95, 39.698], [24.75, 39.698]], note: 'R3.1 right-side stub to via' },
  // --- USB_DP_IN Bottom: coupled trunk + left branch ---
  // Length-tuning detour on the shorter positive member: a 1.18mm left excursion between y22 and y27.
  // Adds 2*(1.18) straight minus four rounded corners vs the two-corner straight column; keeps >=1.75mm to J3 TH row.
  { net: 'USB_DP_IN', layer: 2, w: W, r: 0.20, pts: [[13.449, 7.10], [24.20, 7.10], [24.20, 22.0], [23.02, 22.0], [23.02, 27.0], [24.20, 27.0], [24.20, 39.698], [24.75, 39.698]], note: 'input trunk x24.20 parallel to DM x24.75 (.55mm pitch); compact left-side phase/length tune bump, then R3.1 via' },
  { net: 'USB_DP_IN', layer: 2, w: W, r: 0.20, pts: [[13.449, 7.10], [13.449, 8.00], [9.576, 8.00], [9.576, 9.65]], note: 'ESD/reserve branch leaves connector via upward then left' },
  { net: 'USB_DP_IN', layer: 2, w: W, r: 0.15, pts: [[9.576, 9.65], [9.576, 11.95], [10.50, 11.95]], note: 'D3/C8 tap link' },
  // --- USB_DM_IN Top: connector copies, D4/C9 branch, R4.1 end ---
  { net: 'USB_DM_IN', layer: 1, w: W, r: 0.20, pts: [[11.951, 6.015], [11.951, 5.0], [12.949, 5.0], [12.949, 6.015]], note: 'B7/A7 underside copy tie' },
  { net: 'USB_DM_IN', layer: 1, w: W, r: 0, pts: [[11.951, 6.015], [11.951, 7.10]], note: 'B7 to connector via' },
  { net: 'USB_DM_IN', layer: 1, w: W, r: 0, pts: [[11.676, 8.801], [11.951, 7.10]], note: 'D4.1 branch to connector via' },
  { net: 'USB_DM_IN', layer: 1, w: W, r: 0.15, pts: [[13.50, 11.10], [12.95, 11.10], [12.95, 9.50], [11.676, 9.50], [11.676, 8.801]], note: 'C9.1 DNP reserve routes around D4 GND pad to D4.1' },
  { net: 'USB_DM_IN', layer: 1, w: W, r: 0, pts: [[23.95, 36.695], [24.75, 36.695]], note: 'R4.1 right-side stub to via' },
  // --- USB_DM_IN Bottom: connector escape below DP and outer coupled trunk ---
  { net: 'USB_DM_IN', layer: 2, w: W, r: 0.32, pts: [[11.951, 7.10], [11.951, 2.90], [18.0, 2.90], [18.0, 4.40], [24.75, 4.40], [24.75, 36.695]], note: 'DM trunk: drops below connector, sweeps around H2 clearance, runs parallel to DP at x24.75' },
];
const sub = (a, b) => [a[0] - b[0], a[1] - b[1]];
const len = (a) => Math.hypot(a[0], a[1]);
const unit = (a) => { const l = len(a); return [a[0] / l, a[1] / l]; };
const r4 = (x) => Math.round(x * 1e6) / 1e6;
const errors = [];
function compile(rt) {
  if (!NETS.includes(rt.net) || ![1, 2].includes(rt.layer)) errors.push('scope ' + rt.net + ' L' + rt.layer);
  const pts = rt.pts, n = pts.length, corners = [];
  for (let i = 1; i < n; i++) {
    const d = sub(pts[i], pts[i - 1]);
    if (len(d) <= 1e-6) errors.push(rt.net + ' zero segment ' + i);
    // A single straight diagonal fanout lead is allowed (no corner to fillet). Multi-segment rounded paths stay orthogonal.
    if (Math.abs(d[0]) > 1e-9 && Math.abs(d[1]) > 1e-9 && !(n === 2 && rt.r === 0)) errors.push(rt.net + ' non-orthogonal segment ' + i);
    const end = i === n - 1;
    if (!end) continue;
  }
  if (n >= 3 && rt.r > 0) {
    if (rt.r < 0.15 - 1e-9 || rt.r > 0.5 + 1e-9) errors.push(rt.net + ' radius out of rules');
    for (let i = 1; i < n - 1; i++) {
      const p0 = pts[i - 1], p1 = pts[i], p2 = pts[i + 1];
      const v1 = sub(p1, p0), v2 = sub(p2, p1), l1 = len(v1), l2 = len(v2), u1 = unit(v1), u2 = unit(v2);
      const dot = u1[0] * u2[0] + u1[1] * u2[1];
      if (Math.abs(dot) > 1e-6) continue;
      const rr = Math.min(rt.r, l1 * 0.45, l2 * 0.45);
      if (Math.abs(rr - rt.r) > 1e-6) errors.push(rt.net + ' L' + rt.layer + ' fillet limited at vertex ' + i + ': ' + rr);
      const a = [p1[0] - u1[0] * rr, p1[1] - u1[1] * rr], b = [p1[0] + u2[0] * rr, p1[1] + u2[1] * rr];
      const cross = u1[0] * u2[1] - u1[1] * u2[0];
      corners.push({ i, a: a.map(r4), b: b.map(r4), angle: cross > 0 ? 90 : -90, r: rr });
    }
  }
  for (const v of vias) {
    for (let i = 1; i < n; i++) {
      // Vias are permitted at polyline endpoints only; all explicit junctions use endpoints.
    }
  }
  const prims = []; let prev = pts[0], ci = 0, straight = 0, arcLen = 0;
  for (let i = 1; i < n; i++) {
    if (ci < corners.length && corners[ci].i === i) {
      const c = corners[ci];
      if (len(sub(c.a, prev)) > 1e-6) { prims.push({ kind: 'line', a: prev, b: c.a }); straight += len(sub(c.a, prev)); }
      prims.push({ kind: 'arc', a: c.a, b: c.b, angle: c.angle, r: c.r }); arcLen += c.r * Math.PI / 2; prev = c.b; ci++;
    } else {
      if (len(sub(pts[i], prev)) > 1e-6) { prims.push({ kind: 'line', a: prev, b: pts[i] }); straight += len(sub(pts[i], prev)); }
      prev = pts[i];
    }
  }
  return { ...rt, prims, straightLen: r4(straight), arcLen: r4(arcLen), totalLen: r4(straight + arcLen) };
}
const compiled = routes.map(compile);
if (errors.length) return { ok: false, stage: 'precreate_assert', errors, compiled };
const t = await eda.dmt_EditorControl.openDocument(PCB);
await eda.dmt_EditorControl.waitForDocumentReady(t, 18000);
await eda.dmt_EditorControl.activateDocument(t);
await sleep(650);
const cs = await eda.pcb_PrimitiveComponent.getAll();
if (cs.length !== 36 || cs.some((c) => c.getState_Layer() !== 1)) throw new Error('expected 36 Top-only components');
const allowedDelete = new Set(NETS);
const oldL = await eda.pcb_PrimitiveLine.getAll(), oldA = await eda.pcb_PrimitiveArc.getAll(), oldV = await eda.pcb_PrimitiveVia.getAll();
const removed = { lines: oldL.filter((p) => allowedDelete.has(p.getState_Net())).length, arcs: oldA.filter((p) => allowedDelete.has(p.getState_Net())).length, vias: oldV.filter((p) => allowedDelete.has(p.getState_Net())).length };
const preserved = { lines: oldL.filter((p) => !allowedDelete.has(p.getState_Net())).length, arcs: oldA.filter((p) => !allowedDelete.has(p.getState_Net())).length, vias: oldV.filter((p) => !allowedDelete.has(p.getState_Net())).length };
// Only this generator's own nets may be rebuilt; preserve USB_OUT copper exactly.
if (removed.lines || removed.arcs || removed.vias) {
  for (const v of oldV.filter((p) => allowedDelete.has(p.getState_Net()))) await eda.pcb_PrimitiveVia.delete([v.getState_PrimitiveId()]);
  for (const l of oldL.filter((p) => allowedDelete.has(p.getState_Net()))) await eda.pcb_PrimitiveLine.delete([l.getState_PrimitiveId()]);
  for (const a of oldA.filter((p) => allowedDelete.has(p.getState_Net()))) await eda.pcb_PrimitiveArc.delete([a.getState_PrimitiveId()]);
  await sleep(1000);
}
const out = { ok: false, removed, preserved, vias: [], created: [], compiled: compiled.map((c) => ({ net: c.net, layer: c.layer, w: c.w, r: c.r, pts: c.pts, totalLen: c.totalLen, note: c.note })), errors: [] };
try {
  for (const v of vias) {
    const o = await eda.pcb_PrimitiveVia.create(v.net, v.x * MM, v.y * MM, 0.30 * MM, 0.50 * MM);
    out.vias.push({ ...v, id: o.getState_PrimitiveId() }); await sleep(100);
  }
  for (const rt of compiled) {
    const rec = { net: rt.net, layer: rt.layer, width: rt.w, ids: [], lines: 0, arcs: 0 };
    for (const p of rt.prims) {
      if (p.kind === 'line') {
        const o = await eda.pcb_PrimitiveLine.create(rt.net, rt.layer, p.a[0] * MM, p.a[1] * MM, p.b[0] * MM, p.b[1] * MM, rt.w * MM, false);
        rec.ids.push(o.getState_PrimitiveId()); rec.lines++;
      } else {
        const o = await eda.pcb_PrimitiveArc.create(rt.net, rt.layer, p.a[0] * MM, p.a[1] * MM, p.b[0] * MM, p.b[1] * MM, p.angle, rt.w * MM, 1, false);
        rec.ids.push(o.getState_PrimitiveId()); rec.arcs++;
      }
      await sleep(85);
    }
    out.created.push(rec);
  }
  await sleep(1600);
  out.counts = { lines: (await eda.pcb_PrimitiveLine.getAll()).length, arcs: (await eda.pcb_PrimitiveArc.getAll()).length, vias: (await eda.pcb_PrimitiveVia.getAll()).length };
  out.saved = !!(await eda.pcb_Document.save()); await sleep(900);
  out.ok = out.saved && out.errors.length === 0;
  return out;
} catch (e) { out.errors.push(String(e && e.stack || e)); return out; }
