/**
 * uno-c1c6-opt-apply-p1.src.js — E31：P1 U2 簇 C1/C6 竖放重排（本地 HALF_OFFLINE）
 *
 * 改 P1（1ea7c759aced6d86）仅 U2 去耦附近：
 *   - C1(100nF) 从 rot180 移至 (690,365) rot270：pin1 CH_V3 上接 U2.4，pin2 GND 下接就近 Ground；
 *   - C6(10uF) 在 (1000,415) rot270：pin1 +5V 上接 U2.16 树，pin2 GND 下接就近 Ground；
 *   - 删旧 4 线（CH_V3、C1 GND、C6 GND、+5V 树）与 2 个旧 GND flag；保留 Power +5V flag@(955,415)。
 *   其余 21 根 P1 导线、器件 J1/U2/R1..R4 与其他页不动；目标 netMap 保持不变。
 *
 * 生成：python scripts/lib/compose_code_file.py scripts/build/uno-c1c6-opt-apply-p1.src.js scripts/build/uno-c1c6-opt-apply-p1.js
 */
// @@include ../lib/preflight.js
const PID = '06510fed4095edb453cb41b70b00c1d1f09f67e935ab59a5028c7c84fcdfd881';
const PAGE = '1ea7c759aced6d86';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const t0 = Date.now();
const out = { kind: 'uno-c1c6-opt-apply-p1', steps: [] };
const mark = (k, extra) => out.steps.push({ k, ms: Date.now() - t0, ...(extra || {}) });

const REMOVE_WIRES = [
  'cb70037e5a0e2e9d', // CH_V3 U2.4 → C1.1
  'c52fe4e15b2880b9', // C1.2 → GND@640,385
  '098bd9c15dc5339b', // C6.2 → GND@1040,415
  '3abcf0303c30916b', // +5V U2.16—Power@955,415—C6.1
];
const REMOVE_FLAGS = ['5d4e69ec8e1ea5dd', '6c98fee61f956875'];
const KEEP_POWER_FLAG = '86555fce93fffeac';

const MOVES = [
  { des: 'C1', id: '88ba925927f98b48', x: 690, y: 365, rot: 270, kind: 'cap' },
  { des: 'C6', id: '36b1359f3c7c1c69', x: 1000, y: 415, rot: 270, kind: 'cap' },
];
const EXPECTED_PINS = {
  C1: [{ n: '1', x: 690, y: 385 }, { n: '2', x: 690, y: 345 }],
  C6: [{ n: '1', x: 1000, y: 435 }, { n: '2', x: 1000, y: 395 }],
};
const FLAGS = [
  { key: 'C1_GND', type: 'Ground', net: 'GND', x: 690, y: 325, rot: 0 },
  { key: 'C6_GND', type: 'Ground', net: 'GND', x: 1000, y: 375, rot: 0 },
];
const GROUPS = [
  { key: 'CH_V3', net: 'CH_V3', showName: true, labelAt: { x: 785, y: 385, rot: 0 }, segs: [[815, 385, 690, 385]] },
  { key: 'C1_GND', net: 'GND', showName: false, segs: [[690, 345, 690, 325]] },
  {
    key: 'C6_5V', net: '+5V', showName: false,
    segs: [[905, 415, 955, 415], [955, 415, 980, 415], [980, 415, 980, 435], [980, 435, 1000, 435]],
  },
  { key: 'C6_GND', net: 'GND', showName: false, segs: [[1000, 395, 1000, 375]] },
];
const BOX = { x1: 580, y1: 20, x2: 1150, y2: 760 };
const MARGIN = 20;

const parseSrc = (src) => {
  const recs = [];
  for (const ln of String(src || '').split(/\r?\n/)) {
    const p = ln.indexOf('||');
    if (p < 0) continue;
    try {
      const head = JSON.parse(ln.slice(0, p).trim());
      const bs = ln.slice(p + 2).trim().replace(/\|+\s*$/, '').trim();
      recs.push({ type: head.type, id: head.id, body: JSON.parse(bs) });
    } catch (e) { /* LINE / ATTR shells */ }
  }
  return recs;
};
const canon = (s) => {
  const x1 = Number(s[0]), y1 = Number(s[1]), x2 = Number(s[2]), y2 = Number(s[3]);
  const sw = (x1 > x2) || (x1 === x2 && y1 > y2);
  return sw ? [x2, y2, x1, y1] : [x1, y1, x2, y2];
};
const segKey = (s) => canon(s).join(',');
const segsKey = (arr) => arr.map(segKey).sort().join('|');
const near = (a, b) => Math.abs(Number(a) - Number(b)) < 0.01;

async function readState() {
  const ws = (await eda.sch_PrimitiveWire.getAll()) || [];
  const cs = (await eda.sch_PrimitiveComponent.getAll()) || [];
  const attrs = (await eda.sch_PrimitiveAttribute.getAll()) || [];
  await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);
  const src = await eda.sys_FileManager.getDocumentSource('active');
  const srcGroups = {};
  for (const r of parseSrc(src)) {
    if (r.type === 'LINE' && r.body && r.body.lineGroup) {
      const g = String(r.body.lineGroup);
      (srcGroups[g] = srcGroups[g] || { lines: [], nets: [] }).lines.push([
        Number(r.body.startX), -Number(r.body.startY), Number(r.body.endX), -Number(r.body.endY),
      ]);
    }
    if (r.type === 'ATTR' && r.body && r.body.key === 'NET' && r.body.parentId) {
      const g = String(r.body.parentId);
      (srcGroups[g] = srcGroups[g] || { lines: [], nets: [] }).nets.push(String(r.body.value));
    }
  }
  return { ws, cs, attrs, srcGroups };
}

const allWireEndpoints = () => GROUPS.flatMap((g) => g.segs.flatMap((s) => [{ x: s[0], y: s[1] }, { x: s[2], y: s[3] }]));
const allPlannedPoints = () => [
  ...MOVES.map((m) => ({ x: m.x, y: m.y, label: m.des })),
  ...Object.values(EXPECTED_PINS).flat().map((p) => ({ x: p.x, y: p.y, label: p.n })),
  ...allWireEndpoints(),
  ...FLAGS.map((f) => ({ x: f.x, y: f.y, label: f.key })),
  ...GROUPS.filter((g) => g.labelAt).map((g) => ({ ...g.labelAt, label: g.net })),
];

try {
  const tab = PAGE + '@' + PID;
  await eda.dmt_EditorControl.openDocument(PAGE).catch(() => null);
  await eda.dmt_EditorControl.waitForDocumentReady(tab, 20000).catch(() => null);
  await eda.dmt_EditorControl.activateDocument(tab).catch(() => null);
  await sleep(900);
  const cur = await eda.dmt_Schematic.getCurrentSchematicPageInfo();
  out.current = cur ? { uuid: cur.uuid, name: cur.name } : null;
  if (!cur || cur.uuid !== PAGE) throw new Error('NOT_ACTIVE_PAGE ' + JSON.stringify(out.current));

  const st0 = await readState();
  out.before = { wires: st0.ws.length, comps: st0.cs.length };
  out.oldPresent = {
    wires: REMOVE_WIRES.filter((id) => st0.ws.some((w) => String(w.primitiveId) === id)),
    flags: REMOVE_FLAGS.filter((id) => st0.cs.some((c) => String(c.primitiveId) === id)),
    keepPower: st0.cs.some((c) => String(c.primitiveId) === KEEP_POWER_FLAG),
  };
  if (out.oldPresent.wires.length !== REMOVE_WIRES.length) throw new Error('REMOVE_WIRES_NOT_COMPLETE ' + JSON.stringify(out.oldPresent));
  if (out.oldPresent.flags.length !== REMOVE_FLAGS.length) throw new Error('REMOVE_FLAGS_NOT_COMPLETE ' + JSON.stringify(out.oldPresent));
  if (!out.oldPresent.keepPower) throw new Error('KEEP_POWER_FLAG_NOT_FOUND');

  const pf = __lcedaPreflight.createPreflight();
  const oldSet = new Set(REMOVE_WIRES);
  const existingSegs = [];
  for (const [id, sg] of Object.entries(st0.srcGroups)) if (!oldSet.has(id)) existingSegs.push(...sg.lines);
  pf.assertGridPoints(allPlannedPoints(), 'planned');
  pf.assertWireGroups(GROUPS);
  pf.assertWireConflicts(GROUPS, existingSegs);
  pf.assertOrientations(MOVES);

  const plannedPins = [];
  for (const c of st0.cs) {
    let des = null;
    try { des = c.getState_Designator(); } catch (e) {}
    if (!des) continue;
    if (EXPECTED_PINS[des]) {
      for (const p of EXPECTED_PINS[des]) plannedPins.push({ x: p.x, y: p.y, label: des + '.' + p.n });
    } else {
      const ps = (await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.primitiveId)) || [];
      for (const p of ps) plannedPins.push({ x: p.x, y: p.y, label: des + '.' + String(p.pinNumber ?? p.number) });
    }
  }
  const plannedLabels = GROUPS.filter((g) => g.showName).map((g) => ({ x: g.labelAt.x, y: g.labelAt.y, text: g.net }));
  pf.assertCoincidence(plannedPins, plannedLabels);
  pf.assertLabels(plannedLabels);
  pf.assertSymbols(FLAGS, allWireEndpoints(), plannedPins);
  pf.assertInsideBox(allPlannedPoints().filter((p) => p.x >= 580), BOX, MARGIN, 'P1-c2');
  out.preflight = pf.summary();
  mark('preflight', { errors: pf.errors.length });
  if (pf.errors.length) { out.aborted = true; out.totalMs = Date.now() - t0; return out; }

  out.delWires = await eda.sch_PrimitiveWire.delete(REMOVE_WIRES);
  await sleep(1000);
  out.delFlags = await eda.sch_PrimitiveComponent.delete(REMOVE_FLAGS);
  await sleep(1000);
  mark('deletedOld');

  out.moves = [];
  for (const m of MOVES) {
    let ret = null, err = null;
    try { ret = await eda.sch_PrimitiveComponent.modify(m.id, { x: m.x, y: m.y, rotation: m.rot }); }
    catch (e) { err = String(e).slice(0, 200); }
    out.moves.push({ des: m.des, ret, err });
    await sleep(500);
  }
  await sleep(800);
  out.actualMovedPins = {};
  for (const m of MOVES) {
    const ps = ((await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(m.id)) || []).map((p) => ({ n: String(p.pinNumber ?? p.number), x: p.x, y: p.y, rot: p.rotation }));
    out.actualMovedPins[m.des] = ps;
    for (const e of EXPECTED_PINS[m.des]) {
      if (!ps.some((p) => p.n === e.n && near(p.x, e.x) && near(p.y, e.y))) {
        pf.err('PIN_PREDICTION_MISMATCH', `${m.des}.${e.n} expected (${e.x},${e.y})`, { actual: ps });
      }
    }
  }
  if (pf.errors.length) {
    out.abortedAfterMove = true; out.preflight = pf.summary(); out.totalMs = Date.now() - t0;
    return out;
  }
  mark('moved');

  out.created = [];
  for (const g of GROUPS) {
    let r = null, err = null;
    try { r = await eda.sch_PrimitiveWire.create(g.segs, g.net); } catch (e) { err = String(e).slice(0, 200); }
    const id = r && (r.primitiveId || r.id) ? String(r.primitiveId || r.id) : null;
    out.created.push({ key: g.key, net: g.net, id, err });
    await sleep(240);
  }
  await sleep(800);
  mark('createdWires');

  out.flagsCreated = [];
  for (const f of FLAGS) {
    let r = null, err = null;
    try { r = await eda.sch_PrimitiveComponent.createNetFlag(f.type, f.net, f.x, f.y, f.rot, false); }
    catch (e) { err = String(e).slice(0, 200); }
    out.flagsCreated.push({ key: f.key, id: r && r.primitiveId ? String(r.primitiveId) : null, type: f.type, net: f.net, x: f.x, y: f.y, rot: f.rot, err });
    await sleep(240);
  }
  await sleep(800);
  mark('createdFlags');

  // 新 Ground flag 的 Name 打开显示（布尔 false 不会自动显示 GND）
  let stFlag = await readState();
  out.flagNameOps = [];
  for (const fc of out.flagsCreated) {
    if (!fc.id) continue;
    for (const a of stFlag.attrs.filter((x) => String(x.parentPrimitiveId) === fc.id && x.key === 'Name')) {
      if (a.valueVisible === false) {
        let r = null, err = null;
        try { r = await eda.sch_PrimitiveAttribute.modify(a.primitiveId, { valueVisible: true }); } catch (e) { err = String(e).slice(0, 120); }
        out.flagNameOps.push({ key: fc.key, attrId: a.primitiveId, r, err });
        await sleep(100);
      }
    }
  }
  await sleep(500);
  mark('flagNamesShown');

  // 线上 Name：CH_V3 可见并定锚；其他隐藏
  const st1 = await readState();
  const createdByKey = Object.fromEntries(out.created.map((x) => [x.key, x.id]));
  out.nameOps = [];
  for (const g of GROUPS) {
    const id = createdByKey[g.key];
    const names = st1.attrs.filter((a) => String(a.parentPrimitiveId) === id && a.key === 'Name');
    if (names.length !== 1) pf.err('NAME_COUNT', `${g.key} expected exactly 1 Name, got ${names.length}`);
    for (const a of names) {
      const patch = g.showName ? { valueVisible: true, x: g.labelAt.x, y: g.labelAt.y, rotation: g.labelAt.rot || 0 } : { valueVisible: false };
      let r = null, err = null;
      try { r = await eda.sch_PrimitiveAttribute.modify(a.primitiveId, patch); } catch (e) { err = String(e).slice(0, 160); }
      out.nameOps.push({ key: g.key, attrId: a.primitiveId, text: String(a.value), patch, r, err });
      await sleep(100);
    }
  }
  await sleep(700);
  mark('nameOps');

  out.save = await eda.sch_Document.save().catch((e) => 'ERR ' + String(e).slice(0, 160));
  await sleep(1300);
  const st2 = await readState();
  out.after = { wires: st2.ws.length, comps: st2.cs.length };

  out.groupChecks = [];
  let okAll = true;
  for (const g of GROUPS) {
    const id = createdByKey[g.key];
    const sg = id ? st2.srcGroups[id] : null;
    const wireOk = !!sg && sg.lines.length === g.segs.length && segsKey(sg.lines) === segsKey(g.segs) && sg.nets.length === 1 && sg.nets[0] === g.net;
    if (!wireOk) { okAll = false; pf.err('GROUP_READBACK', `${g.key} readback mismatch`, sg); }
    const names = st2.attrs.filter((a) => String(a.parentPrimitiveId) === id && a.key === 'Name').map((a) => ({ id: a.primitiveId, value: String(a.value), vis: a.valueVisible, x: a.x, y: a.y, rot: a.rotation }));
    const namesOk = names.length === 1 && (g.showName ? (names[0].vis !== false && names[0].x === g.labelAt.x && names[0].y === g.labelAt.y) : names[0].vis === false);
    if (!namesOk) { okAll = false; pf.err('NAME_READBACK', `${g.key} Name readback mismatch`, names); }
    out.groupChecks.push({ key: g.key, net: g.net, id, segCount: sg ? sg.lines.length : 0, srcNets: sg ? sg.nets : null, wireOk, names });
  }
  out.okAllGroups = okAll;

  out.flagsFinal = [];
  for (const fc of out.flagsCreated) {
    const obj = fc.id ? st2.cs.find((c) => String(c.primitiveId) === fc.id) : null;
    const pin = obj ? ((await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(fc.id)) || [])[0] : null;
    const fn = fc.id ? st2.attrs.filter((a) => String(a.parentPrimitiveId) === fc.id && a.key === 'Name') : [];
    const flagOk = !!obj && obj.componentType === 'netflag' && String(obj.net) === fc.net && near(obj.x, fc.x) && near(obj.y, fc.y)
      && Number(obj.rotation || 0) === fc.rot && !!pin && near(pin.x, fc.x) && near(pin.y, fc.y) && fn.length === 1 && fn[0].valueVisible === true;
    if (!flagOk) { okAll = false; pf.err('FLAG_READBACK', `${fc.key} flag readback mismatch`, { obj: obj && { net: obj.net, x: obj.x, y: obj.y, rot: obj.rotation, ctype: obj.componentType }, pin, fn }); }
    out.flagsFinal.push({ key: fc.key, id: fc.id, ok: flagOk, net: obj ? obj.net : null, x: obj ? obj.x : null, y: obj ? obj.y : null, rot: obj ? obj.rotation : null, pin: pin ? { x: pin.x, y: pin.y } : null, names: fn.map((a) => ({ value: String(a.value), x: a.x, y: a.y, vis: a.valueVisible })) });
  }
  // 保留的 Power +5V flag 必须仍在原位
  const kp = st2.cs.find((c) => String(c.primitiveId) === KEEP_POWER_FLAG);
  out.keepPowerFlag = kp ? { net: kp.net, x: kp.x, y: kp.y, rot: kp.rotation } : null;
  if (!out.keepPowerFlag || out.keepPowerFlag.net !== '+5V') { okAll = false; pf.err('KEEP_POWER_MISSING', 'kept Power +5V flag missing', out.keepPowerFlag); }
  mark('readback');

  const drc = await eda.sch_Drc.check(true, false, true).catch((e) => 'ERR ' + String(e).slice(0, 120));
  out.drcN = Array.isArray(drc) ? drc.length : String(drc).slice(0, 140);
  out.drc = Array.isArray(drc) ? drc.map((e) => ({ type: e.type, rule: e.rule, primitives: (e.raw && e.raw.primitives) || e.primitives || null })) : null;
  out.postflight = pf.summary();
  out.ok = out.okAllGroups && pf.errors.length === 0;
  mark('done');
} catch (e) {
  out.err = String((e && e.stack) || e).slice(0, 1200);
}
out.totalMs = Date.now() - t0;
return out;
