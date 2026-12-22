/*
 * L-120 first authorized route batch: USB_OUT_DIFF only (USB_DP / USB_DM), L1 same-layer, no vias.
 * New dedicated generator (does NOT use old single-ended router): explicit rounded orthogonal paths,
 * tangent 90-degree arcs, width 0.20mm, lengths matched to <0.254mm.
 * Idempotent: removes/recreates only the two own nets; refuses to touch any other routed net.
 * Scope: local MCU-side escape/breakout test. Fanouts at R3/R4 are intentionally open at source pitch;
 * no claim of constant coupled spacing or controlled impedance over these short breakout legs.
 */
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const MM = 39.37007874;
const PCB = '4945e25ee5f84cd8';
const ROUTES = [
  { net: 'USB_DP', layer: 1, w: 0.20, r: 0.20, pts: [[23.95, 41.204], [22.80, 41.204], [22.80, 39.70], [21.45, 39.70]] },
  { net: 'USB_DM', layer: 1, w: 0.20, r: 0.18, pts: [[23.95, 38.2015], [23.20, 38.2015], [23.20, 38.946], [22.80, 38.946], [22.80, 38.2015], [21.45, 38.2015]] },
];
const sub = (a, b) => [a[0] - b[0], a[1] - b[1]];
const len = (a) => Math.hypot(a[0], a[1]);
const unit = (a) => { const l = len(a); return [a[0] / l, a[1] / l]; };
const r4 = (x) => Math.round(x * 1e6) / 1e6;
const errors = [];

// Build geometry with generation-time assertions BEFORE any EDA write.
function compile(rt) {
  const pts = rt.pts, n = pts.length, corners = [];
  if (n < 2 || rt.layer !== 1 || !['USB_DP', 'USB_DM'].includes(rt.net)) errors.push('route header/scope ' + rt.net);
  if (Math.abs(rt.w - 0.20) > 1e-9) errors.push(rt.net + ' width != 0.20mm');
  for (let i = 1; i < n; i++) {
    const d = sub(pts[i], pts[i - 1]);
    if (len(d) <= 1e-6) errors.push(rt.net + ' zero segment ' + i);
    if (Math.abs(d[0]) > 1e-9 && Math.abs(d[1]) > 1e-9) errors.push(rt.net + ' non-orthogonal segment ' + i);
  }
  if (n >= 3 && rt.r > 0) {
    if (rt.r < 0.15 - 1e-9 || rt.r > 0.5 + 1e-9) errors.push(rt.net + ' fillet radius outside [0.15,0.5]');
    for (let i = 1; i < n - 1; i++) {
      const p0 = pts[i - 1], p1 = pts[i], p2 = pts[i + 1];
      const v1 = sub(p1, p0), v2 = sub(p2, p1), l1 = len(v1), l2 = len(v2), u1 = unit(v1), u2 = unit(v2);
      const dot = u1[0] * u2[0] + u1[1] * u2[1];
      if (Math.abs(dot) > 1e-6) continue; // straight-through sample point, no fillet needed
      const rr = Math.min(rt.r, l1 * 0.45, l2 * 0.45);
      if (Math.abs(rr - rt.r) > 1e-6) errors.push(rt.net + ' fillet limited at vertex ' + i + ': ' + rr);
      const a = [p1[0] - u1[0] * rr, p1[1] - u1[1] * rr], b = [p1[0] + u2[0] * rr, p1[1] + u2[1] * rr];
      const cross = u1[0] * u2[1] - u1[1] * u2[0];
      const turnDeg = Math.round(Math.abs(Math.atan2(cross, dot)) * 180 / Math.PI);
      if (turnDeg !== 90) errors.push(rt.net + ' unexpected turn ' + turnDeg);
      corners.push({ i, a: a.map(r4), b: b.map(r4), angle: cross > 0 ? 90 : -90, r: rr });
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
const compiled = ROUTES.map(compile);
const difflen = Math.abs(compiled[0].totalLen - compiled[1].totalLen);
if (difflen > 0.254) errors.push('diff pair length mismatch ' + difflen + ' > 0.254');
if (errors.length) return { ok: false, stage: 'precreate_assert', errors, compiled };

const t = await eda.dmt_EditorControl.openDocument(PCB);
await eda.dmt_EditorControl.waitForDocumentReady(t, 18000);
await eda.dmt_EditorControl.activateDocument(t);
await sleep(650);
const cs = await eda.pcb_PrimitiveComponent.getAll();
if (cs.length !== 36 || cs.some((c) => c.getState_Layer() !== 1)) throw new Error('expected 36 Top-only components');
const allowed = new Set(ROUTES.map((r) => r.net));
const oldL = await eda.pcb_PrimitiveLine.getAll(), oldA = await eda.pcb_PrimitiveArc.getAll(), oldV = await eda.pcb_PrimitiveVia.getAll();
const other = [...oldL, ...oldA, ...oldV].filter((p) => !allowed.has(p.getState_Net()));
if (other.length) throw new Error('refusing: unrelated routed primitives exist: ' + other.length);
const removed = { lines: oldL.length, arcs: oldA.length, vias: oldV.length };
// Remove own old copper for idempotent rebuild (no other-net objects touched).
for (const [kind, list] of [['line', oldL], ['arc', oldA]]) {
  for (const p of list) {
    if (kind === 'line') await eda.pcb_PrimitiveLine.delete([p.getState_PrimitiveId()]); else await eda.pcb_PrimitiveArc.delete([p.getState_PrimitiveId()]);
  }
}
await sleep(1000);
const out = { ok: false, removed, created: [], compiled: compiled.map((c) => ({ net: c.net, layer: c.layer, width: c.w, radius: c.r, pts: c.pts, straightLen: c.straightLen, arcLen: c.arcLen, totalLen: c.totalLen })), errors: [] };
try {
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
      await sleep(120);
    }
    out.created.push(rec);
  }
  await sleep(1600);
  out.counts = { lines: (await eda.pcb_PrimitiveLine.getAll()).length, arcs: (await eda.pcb_PrimitiveArc.getAll()).length, vias: (await eda.pcb_PrimitiveVia.getAll()).length };
  out.saved = !!(await eda.pcb_Document.save());
  await sleep(900);
  out.ok = out.saved && out.counts.lines + out.counts.arcs > 0;
  return out;
} catch (e) { out.errors.push(String(e && e.stack || e)); return out; }
