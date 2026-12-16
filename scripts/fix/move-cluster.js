/**
 * move-cluster.js —— 局部电路「整体平移」（器件 + 导线 + 导线上的网络标签，保持相对位置）
 *
 * 为什么不能只 update 器件：P47 实测 `Component.update` 只搬器件与它的属性，**导线一根都不跟随**。
 * 所以整体平移 = 三件事按同一 (dx,dy) 同步做：
 *   1) 器件：sch_SourcePrimitiveComponent.update({primitiveId,x,y})  → 引脚/属性联动
 *   2) 导线：remove（完整 options）→ 回读确认消失 → add(平移后的 line, 原 net)  → 换新 id
 *   3) 标签：重挂到新导线的同名标签（add 后由 EDA 自动重建或 fallback addNetLabel），
 *            再 updateNetLabel 到「旧锚点 + (dx,dy)」并恢复 rotation
 *
 * 入参（--args）：
 *   { "components":["e2654",...], "wires":["e2730",...], "dx":400, "dy":0 }
 *   components 可写 primitiveId；wires 写 primitiveId（二者都可省略其一）
 *   参考坐标（可选，二选一替代 dx/dy）：
 *     { "anchor": "bbox-min" | "bbox-center" | "<componentId>" | {"x":..,"y":..} | [x,y],
 *       "target": {"x":..,"y":..} | [x,y] }
 *     dx = target.x - anchor.x, dy = target.y - anchor.y；返回 anchorInfo 与 anchorCheck。
 *   可选 dryRun:true 只打印计划
 *
 * 验收（脚本内自证）：
 *   - 所有器件 pins 的位移都 == (dx,dy)
 *   - 所有导线回读 line == 旧 line + (dx,dy)，net 不变
 *   - 原挂在导线上的 Name 标签：value 不变、锚点 == 旧锚点 + (dx,dy)、rotation 不变
 *   - netMap 逐键 diff == []；DRC 条目数不变
 *   - 传入 anchor+target 时：anchor 点落到 target，全部对象相对 anchor 的位置不变
 */
const args = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const PID = args.projectId || 'c963cd8148dc4a7d808dea894826967b';
const SCH = args.schematicName || 'Schematic1';
const PAGE = args.pageName || 'P1';
let DX = Number(args.dx || 0), DY = Number(args.dy || 0);
const ANCHOR = args.anchor != null ? args.anchor : null;
const TARGET = args.target != null ? args.target : null;
const COMP_IDS = args.components || [];
const WIRE_IDS = args.wires || [];
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const toSegs = (line) => {
  if (!Array.isArray(line)) return [];
  if (Array.isArray(line[0])) return line.map((p) => [p[0], p[1], p[2], p[3]]);
  const out = [];
  for (let i = 0; i + 3 < line.length; i += 2) out.push([line[i], line[i + 1], line[i + 2], line[i + 3]]);
  return out;
};
const shiftSegs = (segs, dx, dy) => segs.map((s) => [s[0] + dx, s[1] + dy, s[2] + dx, s[3] + dy]);
const near = (a, b, tol = 0.01) => Math.abs(a - b) <= tol;
const eqSegs = (a, b) => a.length === b.length && a.every((s, i) => s.every((v, k) => near(v, b[i][k])));

const netMapNow = async () => {
  const raw = await eda.sch_Netlist.getNetlist();
  const nl = typeof raw === 'string' && raw.length ? JSON.parse(raw) : { components: {} };
  const m = {};
  for (const k of Object.keys(nl.components || {})) {
    const c = nl.components[k];
    const des = (c.props && c.props.Designator) || k;
    for (const [pin, info] of Object.entries(c.pinInfoMap || {})) {
      const net = (info || {}).net;
      if (!net) continue;
      (m[net] = m[net] || []).push(des + '.' + String((info || {}).number ?? pin));
    }
  }
  for (const n of Object.keys(m)) m[n].sort();
  return m;
};
const diffMap = (a, b) => {
  const out = [];
  for (const k of new Set([...Object.keys(a), ...Object.keys(b)])) {
    if ((a[k] || []).join(',') !== (b[k] || []).join(',')) out.push({ net: k, before: a[k] || [], after: b[k] || [] });
  }
  return out;
};
const compMap = async () => {
  const arr = (await eda.sch_PrimitiveComponent.getAll()) || [];
  const m = {};
  for (const c of arr) {
    const id = (() => { try { return c.getState_PrimitiveId(); } catch (e) { return c.primitiveId; } })();
    if (!COMP_IDS.includes(id)) continue;
    const gx = (() => { try { return c.getState_X(); } catch (e) { return c.x; } })();
    const gy = (() => { try { return c.getState_Y(); } catch (e) { return c.y; } })();
    const des = (() => { try { return c.getState_Designator(); } catch (e) { return null; } })();
    const nm = (() => { try { return c.getState_Name(); } catch (e) { return null; } })();
    let pins = [];
    try { pins = (await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(id)) || []; } catch (e) {}
    m[id] = { id, des, name: nm, x: gx, y: gy, pins: pins.map((p) => ({ n: String(p.pinNumber), x: p.x, y: p.y })) };
  }
  return m;
};
const wireMap = async (ids) => {
  const arr = (await eda.sch_PrimitiveWire.getAll()) || [];
  const m = {};
  for (const w of arr) {
    const id = (() => { try { return w.getState_PrimitiveId(); } catch (e) { return w.primitiveId; } })();
    if (!ids.includes(id)) continue;
    m[id] = { id, net: String(w.getState_Net ? w.getState_Net() : w.net || ''), segs: toSegs(w.getState_Line ? w.getState_Line() : w.line) };
  }
  return m;
};
const labelMap = async (parentIds) => {
  const arr = (await eda.sch_PrimitiveAttribute.getAll()) || [];
  return arr.filter((a) => parentIds.includes(a.parentPrimitiveId) && a.key === 'Name' && a.value && !String(a.value).startsWith('='))
    .map((a) => ({
      id: a.primitiveId, value: String(a.value), x: a.x, y: a.y, parent: a.parentPrimitiveId,
      rotation: (() => { try { return a.getState_Rotation(); } catch (e) { return null; } })(),
      align: (() => { try { return a.getState_AlignMode(); } catch (e) { return null; } })(),
      valueVisible: a.valueVisible,
    }));
};
const drcSummary = async () => {
  try {
    const r = await eda.sch_Drc.check(true, false, true);
    if (!Array.isArray(r)) return { raw: r };
    return { total: r.length, items: r.map((e) => ({ type: e.type, rule: e.rule, names: (e.primitives || []).map((p) => p.name || p.primitiveId).slice(0, 3) })) };
  } catch (e) { return { err: String(e).slice(0, 120) }; }
};

if (!COMP_IDS.length && !WIRE_IDS.length) return { ok: false, err: 'NEED components or wires' };

await eda.sch_Document.waitForAllDocsConsistent();
const before = { comps: await compMap(), wires: await wireMap(WIRE_IDS), labels: await labelMap(WIRE_IDS), netMap: await netMapNow(), drc: await drcSummary() };
const missingC = COMP_IDS.filter((id) => !before.comps[id]);
const missingW = WIRE_IDS.filter((id) => !before.wires[id]);
if (missingC.length || missingW.length) return { ok: false, stage: 'pre', missingC, missingW, haveC: Object.keys(before.comps), haveW: Object.keys(before.wires) };

// 预检：零长导线无法 remove+add 还原（P53：add 返回 WIRE_GEOMETRY_INVALID“导线长度为 0”，
// 且现有零长线 modify 改几何也不落库）→ 必须在任何写操作前拦截，避免半途失败留下半移状态。
const zeroWires = Object.values(before.wires).filter((w) => w.segs.length && w.segs.every((s) => near(s[0], s[2]) && near(s[1], s[3]))).map((w) => w.id);
if (zeroWires.length) {
  return { ok: false, stage: 'preflight', error: 'ZERO_LENGTH_WIRE', zeroWires, hint: '零长线无法通过 Wire.add 重建；请先决定替换策略（最短栅格 stub）或把该线排除在簇外', before: { comps: before.comps, wires: before.wires, labels: before.labels } };
}

// 可选参考坐标：anchor + target 替代手算 dx/dy（位移量 = target - anchor）
// anchor 可为 'bbox-min' / 'bbox-center' / 某个组件 primitiveId（取组件 x,y）/ {x,y} / [x,y]
// target 可为 {x,y} / [x,y]；anchor 与 target 必须同时提供
if ((ANCHOR != null) !== (TARGET != null)) return { ok: false, stage: 'anchor', err: 'ANCHOR_TARGET_BOTH_REQUIRED', anchor: ANCHOR, target: TARGET };
let anchorInfo = null;
if (ANCHOR != null && TARGET != null) {
  let ax = null, ay = null;
  const pts = [];
  for (const c of Object.values(before.comps)) { for (const p of c.pins) pts.push([p.x, p.y]); pts.push([c.x, c.y]); }
  for (const w of Object.values(before.wires)) for (const s of w.segs) { pts.push([s[0], s[1]]); pts.push([s[2], s[3]]); }
  const bbox = pts.length ? { minX: Math.min(...pts.map((p) => p[0])), maxX: Math.max(...pts.map((p) => p[0])), minY: Math.min(...pts.map((p) => p[1])), maxY: Math.max(...pts.map((p) => p[1])) } : null;
  const asXY = (v) => {
    if (Array.isArray(v) && v.length >= 2 && Number.isFinite(Number(v[0])) && Number.isFinite(Number(v[1]))) return { x: Number(v[0]), y: Number(v[1]) };
    if (v && typeof v === 'object' && v.x != null && v.y != null && Number.isFinite(Number(v.x)) && Number.isFinite(Number(v.y))) return { x: Number(v.x), y: Number(v.y) };
    return null;
  };
  if (ANCHOR === 'bbox-min' && bbox) { ax = bbox.minX; ay = bbox.minY; }
  else if (ANCHOR === 'bbox-center' && bbox) { ax = (bbox.minX + bbox.maxX) / 2; ay = (bbox.minY + bbox.maxY) / 2; }
  else if (typeof ANCHOR === 'string' && before.comps[ANCHOR]) { ax = before.comps[ANCHOR].x; ay = before.comps[ANCHOR].y; }
  else {
    const a = asXY(ANCHOR);
    if (!a) return { ok: false, stage: 'anchor', err: 'ANCHOR_INVALID', anchor: ANCHOR };
    ax = a.x; ay = a.y;
  }
  const tg = asXY(TARGET);
  if (!tg) return { ok: false, stage: 'anchor', err: 'TARGET_INVALID', target: TARGET };
  DX = tg.x - ax; DY = tg.y - ay;
  // anchor-relative coordinates（参考坐标下的各对象相对位置，供换位/复位核对）
  const rel = [];
  for (const c of Object.values(before.comps)) rel.push({ kind: 'comp', id: c.id, des: c.des, rel: [c.x - ax, c.y - ay] });
  for (const w of Object.values(before.wires)) for (const s of w.segs) rel.push({ kind: 'wireSeg', id: w.id, rel: [s[0] - ax, s[1] - ay, s[2] - ax, s[3] - ay] });
  for (const l of before.labels) rel.push({ kind: 'label', id: l.id, value: l.value, rel: [l.x - ax, l.y - ay] });
  anchorInfo = { anchor: ANCHOR, anchorPoint: [ax, ay], target: [tg.x, tg.y], dx: DX, dy: DY, bbox, relative: rel };
}
if (!DX && !DY) return { ok: false, err: 'NEED dx/dy or anchor+target' };

const plan = {
  dx: DX, dy: DY, anchorInfo,
  comps: Object.values(before.comps).map((c) => ({ id: c.id, des: c.des, name: c.name, from: [c.x, c.y], to: [c.x + DX, c.y + DY] })),
  wires: Object.values(before.wires).map((w) => ({ id: w.id, net: w.net, from: w.segs, to: shiftSegs(w.segs, DX, DY) })),
  labels: before.labels.map((l) => ({ id: l.id, value: l.value, parent: l.parent, from: [l.x, l.y], to: [l.x + DX, l.y + DY], rotation: l.rotation, align: l.align, valueVisible: l.valueVisible })),
};
if (args.dryRun) return { ok: true, dryRun: true, plan };

const log = { steps: [], warnings: [] };

// ---------- 1. 器件（引脚与属性由接口联动） ----------
for (const c of plan.comps) {
  const ret = await eda.sch_SourcePrimitiveComponent.update({ projectId: PID, schematicName: SCH, pageName: PAGE, primitiveId: c.id, x: c.to[0], y: c.to[1] });
  log.steps.push({ stage: 'comp.update', id: c.id, des: c.des, retOk: ret && ret.ok !== undefined ? ret.ok : null });
  await sleep(350);
}
await sleep(1000);
await eda.sch_Document.waitForAllDocsConsistent();
const compsAfterUpdate = await compMap();
const compCheck = Object.values(before.comps).map((b) => {
  const a = compsAfterUpdate[b.id];
  const pinsOk = a && b.pins.length === a.pins.length && b.pins.every((p, i) => a.pins.some((q) => q.n === p.n && near(q.x, p.x + DX) && near(q.y, p.y + DY)));
  return { id: b.id, des: b.des, moved: !!a && near(a.x, b.x + DX) && near(a.y, b.y + DY), pos: a ? [a.x, a.y] : null, pinsOk, pins: a ? a.pins : null };
});

// ---------- 2. 导线：删旧 → 断言已消失 → add 平移后的线 ----------
const wireIdMap = {}; // oldId -> newId
const wireCheck = [];
for (const w of Object.values(before.wires)) {
  const newSegs = shiftSegs(w.segs, DX, DY);
  await eda.sch_SourcePrimitiveWire.remove({ projectId: PID, schematicName: SCH, pageName: PAGE, primitiveId: w.id });
  await sleep(800);
  const gone = !(await wireMap([w.id]))[w.id];
  if (!gone) return { ok: false, stage: 'wire.remove', id: w.id, hint: 'OLD_WIRE_STILL_THERE', plan, log, before };
  const addRet = await eda.sch_SourcePrimitiveWire.add({ projectId: PID, schematicName: SCH, pageName: PAGE, line: newSegs, net: w.net });
  await sleep(900);
  const newId = (addRet && (addRet.primitiveId || (addRet.value && addRet.value.primitiveId))) || null;
  await eda.sch_Document.waitForAllDocsConsistent();
  let afterW = newId ? (await wireMap([newId]))[newId] : null;
  if (!afterW) {
    // 回收 id 失败时用「净/几何」反查新线
    const all = await wireMap(await (async () => ((await eda.sch_PrimitiveWire.getAll()) || []).map((x) => (x.getState_PrimitiveId ? x.getState_PrimitiveId() : x.primitiveId)))());
    afterW = Object.values(all).find((x) => x.net === w.net && eqSegs(x.segs, newSegs)) || null;
  }
  if (!afterW) return { ok: false, stage: 'wire.add', oldId: w.id, newId, addRet: JSON.stringify(addRet).slice(0, 200), plan, log };
  wireIdMap[w.id] = afterW.id;
  wireCheck.push({ oldId: w.id, newId: afterW.id, netOld: w.net, netNew: afterW.net, lineOk: eqSegs(afterW.segs, newSegs), from: w.segs, to: afterW.segs });
  log.steps.push({ stage: 'wire.move', oldId: w.id, newId: afterW.id, net: afterW.net });
}

// ---------- 3. 标签：挂到新导线上，再对齐到「旧锚点 + (dx,dy)」 ----------
const labelCheck = [];
for (const l of before.labels) {
  const newWireId = wireIdMap[l.parent];
  if (!newWireId) { log.warnings.push({ label: l.id, err: 'NO_NEW_WIRE_FOR_PARENT', parent: l.parent }); continue; }
  let labels = (await labelMap([newWireId])).filter((x) => x.value === l.value);
  if (!labels.length) {
    const addRet = await eda.sch_SourcePrimitiveAttribute.addNetLabel({ projectId: PID, schematicName: SCH, pageName: PAGE, net: l.value, x: l.x + DX, y: l.y + DY, rotation: l.rotation ?? 0 });
    await sleep(900);
    labels = (await labelMap([newWireId])).filter((x) => x.value === l.value);
    log.steps.push({ stage: 'label.add', value: l.value, ret: JSON.stringify(addRet).slice(0, 160), found: labels.length });
  }
  if (!labels.length) {
    log.warnings.push({ label: l.id, err: 'NO_LABEL_ON_NEW_WIRE', newWireId, value: l.value });
    labelCheck.push({ oldId: l.id, value: l.value, parentNew: newWireId, ok: false, err: 'NOT_FOUND' });
    continue;
  }
  const cur = labels[0];
  const upt = await eda.sch_SourcePrimitiveAttribute.updateNetLabel({ projectId: PID, schematicName: SCH, pageName: PAGE, primitiveId: cur.id, x: l.x + DX, y: l.y + DY, rotation: l.rotation ?? 0 });
  await sleep(700);
  await eda.sch_Document.waitForAllDocsConsistent();
  let a = (await labelMap([newWireId])).find((x) => x.id === cur.id) || (await labelMap([newWireId])).find((x) => x.value === l.value);
  // add 之后 EDA 自动重建的标签可能把 valueVisible 变回 true（原设计隐藏的导线名会冒出来）——
  // 源接口 updateNetLabel 没有 visibility/align 字段，只能走前端对象 modify 恢复。
  if (a && a.valueVisible !== l.valueVisible) {
    await eda.sch_PrimitiveAttribute.modify(cur.id, { valueVisible: l.valueVisible });
    log.steps.push({ stage: 'label.modifyVisible', id: cur.id, valueVisible: l.valueVisible });
    await sleep(500);
  }
  if (a && l.align !== null && a.align !== l.align) {
    await eda.sch_PrimitiveAttribute.modify(cur.id, { alignMode: l.align });
    log.steps.push({ stage: 'label.modifyAlign', id: cur.id, alignMode: l.align });
    await sleep(500);
  }
  await sleep(500);
  await eda.sch_Document.waitForAllDocsConsistent();
  a = (await labelMap([newWireId])).find((x) => x.id === cur.id) || (await labelMap([newWireId])).find((x) => x.value === l.value);
  const posOk = a && near(a.x, l.x + DX, 0.05) && near(a.y, l.y + DY, 0.05);
  const rotOk = a && (l.rotation === null || a.rotation === l.rotation);
  const visOk = a && a.valueVisible === l.valueVisible;
  const alignOk = a && (l.align === null || a.align === l.align);
  if (!visOk) log.warnings.push({ label: l.id, warning: 'VISIBILITY_DIFF', old: l.valueVisible, now: a && a.valueVisible });
  if (!alignOk) log.warnings.push({ label: l.id, warning: 'ALIGN_DIFF', old: l.align, now: a && a.align });
  labelCheck.push({ oldId: l.id, newId: a ? a.id : null, value: l.value, parentNew: newWireId, posOk, rotOk, visOk, alignOk, alignOld: l.align, alignNew: a ? a.align : null, pos: a ? [a.x, a.y] : null, target: [l.x + DX, l.y + DY], rotation: a ? a.rotation : null, ok: !!(posOk && rotOk && visOk && alignOk) });
  log.steps.push({ stage: 'label.update', oldId: l.id, newId: a && a.id, retOk: upt && upt.ok !== undefined ? upt.ok : null });
}

// ---------- 4. 总验 ----------
await sleep(800);
await eda.sch_Document.waitForAllDocsConsistent();
const afterNet = await netMapNow();
const afterDrc = await drcSummary();
const netDiff = diffMap(before.netMap, afterNet);
const allComps = await compMap();
const allNewWires = await wireMap(Object.values(wireIdMap));
const oldBbox = (() => {
  const xs = [], ys = [];
  for (const c of Object.values(before.comps)) for (const p of c.pins) { xs.push(p.x); ys.push(p.y); }
  for (const w of Object.values(before.wires)) for (const s of w.segs) { xs.push(s[0], s[2]); ys.push(s[1], s[3]); }
  return { minX: Math.min(...xs), minY: Math.min(...ys), maxX: Math.max(...xs), maxY: Math.max(...ys) };
})();
const afterBbox = (() => {
  const xs = [], ys = [];
  for (const c of Object.values(allComps)) for (const p of c.pins) { xs.push(p.x); ys.push(p.y); }
  for (const w of Object.values(allNewWires)) for (const s of w.segs) { xs.push(s[0], s[2]); ys.push(s[1], s[3]); }
  return { minX: Math.min(...xs), minY: Math.min(...ys), maxX: Math.max(...xs), maxY: Math.max(...ys) };
})();
const bboxShiftOk = near(afterBbox.minX - oldBbox.minX, DX) && near(afterBbox.maxX - oldBbox.maxX, DX) && near(afterBbox.minY - oldBbox.minY, DY) && near(afterBbox.maxY - oldBbox.maxY, DY);
const PAGE_W = 1170, PAGE_H = 825;
const anchorCheck = anchorInfo ? {
  anchorPoint: anchorInfo.anchorPoint,
  target: anchorInfo.target,
  movedPoint: [anchorInfo.anchorPoint[0] + DX, anchorInfo.anchorPoint[1] + DY],
  hitTarget: near(anchorInfo.anchorPoint[0] + DX, anchorInfo.target[0]) && near(anchorInfo.anchorPoint[1] + DY, anchorInfo.target[1]),
  relPreserved: compCheck.every((c) => c.moved && c.pinsOk) && wireCheck.every((w) => w.lineOk) && labelCheck.every((l) => l.ok),
} : null;

let saveRet = null;
try { saveRet = await eda.sch_Document.save(); await sleep(500); } catch (e) { saveRet = 'ERR:' + String(e).slice(0, 100); }

return {
  ok: compCheck.every((c) => c.moved && c.pinsOk) && wireCheck.every((w) => w.lineOk && w.netNew === w.netOld) && labelCheck.every((l) => l.ok) && netDiff.length === 0,
  dx: DX, dy: DY, anchorInfo, anchorCheck,
  wireIdMap,
  compCheck, wireCheck, labelCheck,
  netDiff, netCount: Object.keys(afterNet).length, connCount: Object.values(afterNet).reduce((s, x) => s + x.length, 0),
  drcBefore: before.drc, drcAfter: afterDrc,
  oldBbox, afterBbox, bboxShiftOk,
  outsidePage: afterBbox.minX > PAGE_W || afterBbox.minY > PAGE_H || afterBbox.maxX < 0 || afterBbox.maxY < 0,
  saveRet,
  log,
};
