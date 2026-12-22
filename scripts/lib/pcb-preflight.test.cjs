const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const pf = require('./pcb-preflight.js');
const ROOT = path.resolve(__dirname, '..', '..');
const rd = (p) => JSON.parse(fs.readFileSync(path.join(ROOT, p), 'utf8').replace(/^\uFEFF/, ''));
const rules = rd('rules/pcb-placement-rules.json');
const specV1 = rd('design/pcb-g4a/placement-spec-v1.json');
const snapV1 = rd('design/pcb-g4a/geometry-snapshot-v1.json').value;
const specV2 = rd('design/pcb-g4a/placement-spec-v2.json');
const snapV2 = rd('design/pcb-g4a/geometry-snapshot-v2-actual.json').value;
const run = (spec, snap) => pf.runPcbPreflight(spec, snap, rules);
const clone = (x) => JSON.parse(JSON.stringify(x));
const codes = (r) => r.errors.map((e) => e.code);
const warnings = (r) => r.warnings.map((e) => e.code);

function shiftRef(snap, ref, dx, dy) {
  const c = snap.components[ref];
  c.x += dx; c.y += dy;
  for (const p of c.pads) p.bbox = [p.bbox[0] + dx, p.bbox[1] + dy, p.bbox[2] + dx, p.bbox[3] + dy];
}

// 1) G4a v1 regression: current layout fails exactly the 7 P-04 L1 relations and P-05 imported text.
{
  const r = run(specV1, snapV1);
  assert.equal(r.ok, false);
  const p04 = r.errors.filter((e) => e.rule === 'P-04');
  assert.equal(p04.length, 7);
  assert.equal(r.by_error_code.P04_PROXIMITY_TOO_FAR, 7);
  assert(r.errors.some((e) => e.code === 'P05_SILK_OVERLAPS_PAD'));
  assert.equal(specV1.waivers.length, 0);
  assert.equal(r.decisions.length, 3);
  assert(r.decisions.every((d) => d.valid));
  assert.equal(r.rules_version, 3);
  assert.equal(r.counts.decisions, 3);
  const d01 = r.decisions.find((d) => d.id === 'D-01');
  assert.equal(d01.winner, 'P-01b');
  const p01b = r.infos.find((i) => i.code === 'P01B_ROW_PITCH_OK');
  assert(Math.abs(p01b.detail.row_pitch_mm - 15.24) < 0.002);
  assert(r.warnings.some((w) => w.code === 'P03_INTERACTIVE_TOO_FAR_FROM_EDGE' && w.refs.includes('SW2')));
  assert(r.warnings.some((w) => w.code === 'P03_INTERACTIVE_TOO_FAR_FROM_EDGE' && w.refs.includes('LED1')));
  assert(r.warnings.some((w) => w.code === 'P02_CLUSTER_TOO_SPREAD' && w.detail.cluster === 'reset_boot'));
}

// 2) G4a v2 actual readback regression: L0–L2 ERROR=0; only L4 P-02 warnings remain.
{
  const r = run(specV2, snapV2);
  assert.equal(r.ok, true, JSON.stringify(r.errors));
  assert.equal(r.errors.length, 0);
  assert.equal(r.warnings.length, 15);
  assert(r.warnings.every((w) => w.code.startsWith('P02_')));
  assert.equal(r.warnings.filter((w) => w.code === 'P02_CLUSTER_TOO_SPREAD').length, 2);
  assert.equal(r.warnings.filter((w) => w.code === 'P02_CLUSTERS_TOO_CLOSE').length, 13);
  const rel = r.infos.find((i) => i.code === 'P04_RELATION_SUMMARY').detail.relations;
  assert.equal(rel.length, 17);
  assert(rel.every((x) => x.edge_gap_mm <= x.limit_mm + 1e-6));
  const byId = Object.fromEntries(rel.map((x) => [x.id, x]));
  assert(Math.abs(byId.C4_to_U2_VOUT.edge_gap_mm - 0.533) < 0.004);
  assert(Math.abs(byId.C2_to_U2_VOUT.edge_gap_mm - 0.276) < 0.004);
  for (const id of ['R7_to_U1_EN', 'R10_to_U1_IO9', 'R8_to_U1_IO8', 'R9_to_U1_IO2']) assert(byId[id].edge_gap_mm <= 5);
  assert(r.infos.some((i) => i.code === 'P05_NO_VISIBLE_TEXT'));
  assert.equal(r.waived.length, 0);
  assert(snapV2.texts.length === 0);
  assert.deepEqual(r.by_error_code, {});
}

// 3) P-01 negative: J2 moved left -> insufficient silk band (and P-01b also breaks, separately tested).
{
  const s = clone(snapV2); shiftRef(s, 'J2', -3.0, 0);
  const r = run(specV2, s);
  assert(codes(r).includes('P01_HEADER_BAND_TOO_NARROW'));
}

// 4) P-01b negative: right header 0.5mm further right -> row pitch 15.74 > 15.24±0.20.
{
  const s = clone(snapV2); shiftRef(s, 'J3', 0.5, 0);
  const r = run(specV2, s);
  assert.deepEqual(codes(r), ['P01B_ROW_PITCH_OUT_OF_RANGE']);
  assert(Math.abs(r.errors[0].detail.row_pitch_mm - 15.74) < 0.002);
}

// 4b) Breadboard required flag must remain true per C-01.
{
  const sp = clone(specV2); sp.breadboard.required = false;
  const r = run(sp, snapV2);
  assert(codes(r).includes('P01B_BREADBOARD_NOT_DECLARED'));
}

// 5) L0 negative: pad outside board / antenna keepout.
{
  const s = clone(snapV2); shiftRef(s, 'C1', 10.0, 0);
  const r = run(specV2, s);
  assert(codes(r).includes('L0_PAD_OUTSIDE_BOARD'));
  const s2 = clone(snapV2); shiftRef(s2, 'C6', 5.0, 1.7); // x/y into antenna keepout (x>=3.7, y>=53)
  const r2 = run(specV2, s2);
  assert(codes(r2).includes('L0_PAD_IN_ANTENNA_KEEPOUT'));
}

// 6) P-04 negative: C6 moved down 6mm -> too far from U1.1. L1 waiver by AI is rejected; user waiver is accepted.
{
  const s = clone(snapV2); shiftRef(s, 'C6', 0, -6.0);
  const r = run(specV2, s);
  assert(codes(r).includes('P04_PROXIMITY_TOO_FAR'));
  const base = r.errors.find((e) => e.code === 'P04_PROXIMITY_TOO_FAR' && e.refs.includes('C6'));
  assert(base && base.rule === 'P-04'); // permission is looked up by the rule/priority table
  const spAI = clone(specV2); spAI.waivers = [{ id: 'w-ai', rule: 'P-04', refs: ['C6', 'U1'], reason: 'test', evidence: 'pic.png', approved_by: 'ai' }];
  const rAI = run(spAI, s);
  assert.equal(rAI.ok, false);
  assert.equal(rAI.rejected_waivers.length, 1);
  assert.match(rAI.rejected_waivers[0].reasons[0].reason, /user_only/);
  const spUser = clone(specV2); spUser.waivers = [{ id: 'w-user', rule: 'P-04', refs: ['C6', 'U1'], reason: 'user accepted risk', evidence: 'chat-2026-12-20', approved_by: 'user' }];
  const rUser = run(spUser, s);
  assert.equal(rUser.ok, true);
  assert.equal(rUser.waived.length, 1);
  const spNoEvidence = clone(spUser); spNoEvidence.waivers[0].evidence = '';
  assert.equal(run(spNoEvidence, s).ok, false);
}

// 7) P-05 negative + L3 AI waiver allowed with evidence.
{
  const s = clone(snapV2);
  const b = s.components.C1.pads[0].bbox;
  s.texts = [{ kind: 'silk', id: 'test-text', text: 'C1', x: b[0], y: b[1], fontSize: 1.0, alignMode: 3, rotation: 0, visible: true }];
  const r = run(specV2, s);
  assert(codes(r).includes('P05_SILK_OVERLAPS_PAD'));
  const sp = clone(specV2); sp.waivers = [{ id: 'w-silk', rule: 'P-05', refs: ['C1'], reason: 'test evidence', evidence: 'render-v1.png', approved_by: 'ai' }];
  const r2 = run(sp, s);
  assert.equal(r2.ok, true);
  assert.equal(r2.waived.length, 1);
  const spBad = clone(sp); spBad.waivers[0].evidence = '';
  assert.equal(run(spBad, s).ok, false);
}

// 8) P-05 bbox estimate + touch boundary semantics.
{
  const box = pf.estimateTextBox({ text: 'ABC', x: 0, y: 0, fontSize: 1, alignMode: 3, rotation: 0 }, rules);
  assert.deepEqual(box.map((v) => +v.toFixed(3)), [0, 0, 1.8, 1]);
  const boxCjk = pf.estimateTextBox({ text: '中', x: 0, y: 0, fontSize: 1, alignMode: 3, rotation: 0 }, rules);
  assert(Math.abs(boxCjk[2] - 1.0) < 1e-9);
  assert.equal(pf.overlap2D([0, 0, 1, 1], [1, 0, 2, 1]), null); // touching is not overlap
  assert(pf.rectGap([0, 0, 1, 1], [2, 0, 3, 1]) === 1);
}

// 9) L-119 P-09: declared component center-axis alignment (R3/R4/R9 vertical rail; F1/D7 horizontal power axis).
{
  const specAlign = rd('design/pcb-g4a/placement-spec-v7-align.json');
  const snapAlign = rd('design/esp32c3-pcb-final/layout-final-align.json').value;
  const r = run(specAlign, snapAlign);
  assert.equal(r.ok, true, JSON.stringify(r.errors));
  assert.equal(r.errors.length, 0);
  const aligned = r.infos.filter((x) => x.code === 'P09_COMPONENT_AXIS_ALIGNED');
  assert.equal(aligned.length, 2);
  const rail = aligned.find((x) => x.detail.id === 'right_vertical_resistor_rail');
  assert.deepEqual(rail.detail.refs, ['R3', 'R4', 'R9']);
  assert.equal(rail.detail.axis, 'x');
  assert(rail.detail.spread_mm <= 0.01);
  const power = aligned.find((x) => x.detail.id === 'usb_vbus_series_power_axis');
  assert.deepEqual(power.detail.refs, ['F1', 'D7']);
  assert.equal(power.detail.axis, 'y');
  assert(power.detail.spread_mm <= 0.01);
  // Center comes from the copper pad envelope, not the raw anchor.
  const r9c = pf.componentAlignmentCenter(snapAlign.components.R9);
  assert(Math.abs(r9c[0] - 23.9497) < 0.001);
  const f1c = pf.componentAlignmentCenter(snapAlign.components.F1);
  assert(Math.abs(f1c[1] - 24.351) < 0.001);
  // Negative: drift R9 0.111mm right -> explicit declared group fails with the alignment code.
  const drifted = clone(snapAlign); shiftRef(drifted, 'R9', 0.111, 0);
  const a = pf.assertComponentAxisAlignment(specAlign.alignmentGroups, drifted);
  assert.equal(a.ok, false);
  assert.equal(a.violations[0].code, 'COMPONENT_AXIS_MISALIGNED');
  assert(Math.abs(a.violations[0].spread_mm - 0.111) < 0.002);
  const rdBad = run(specAlign, drifted);
  assert.equal(rdBad.ok, false);
  assert(rdBad.errors.some((e) => e.code === 'P09_COMPONENT_AXIS_MISALIGNED' && e.refs.includes('R9')));
  // Negative: invalid axis and missing ref are reported, not silently ignored.
  const inv = pf.assertComponentAxisAlignment([{ id: 'bad-axis', refs: ['R3', 'R9'], axis: 'z' }, { id: 'missing', refs: ['R3', 'NOPE'], axis: 'x' }], snapAlign);
  assert.equal(inv.ok, false);
  assert.deepEqual(inv.violations.map((v) => v.code), ['COMPONENT_ALIGNMENT_AXIS_INVALID', 'COMPONENT_ALIGNMENT_REF_MISSING']);
}

console.log('pcb-preflight.test.cjs: PASS');
