// wire-graph-audit.js —— 分支 WIRE 组真实几何审计（读落盘源数据 LINE 记录）
// 为什么需要：sch_PrimitiveWire.getAll().line / getState_Line() 对分支 WIRE 组（2 个以上 LINE 子记录）
//   会把多个子段按链式顺序拼成一条多项式，产生并不存在的斜线段（API 序列化局限，2026-12-19 L-058）。
//   源数据 sys_FileManager.getDocumentSource() 中每个 LINE 独立带 startX/startY/endX/endY/lineGroup，
//   是真实几何；本脚本按 LINE 记录做 overlap / T接 / 端点重合 / 交叉 / 引脚中段接触 检查。
// 用法: invoke --code-file scripts/audit/wire-graph-audit.js [--args '{"tol":0.01}']
const args = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
// 可选：--args '{"pageUuid":"...","projectId":"..."}' 先激活目标页
if (args.pageUuid && args.projectId) {
  const sleep0 = (ms) => new Promise((r) => setTimeout(r, ms));
  const TAB0 = String(args.pageUuid) + '@' + String(args.projectId);
  await eda.dmt_EditorControl.openDocument(String(args.pageUuid)).catch(() => null);
  await eda.dmt_EditorControl.waitForDocumentReady(TAB0, 20000).catch(() => null);
  await eda.dmt_EditorControl.activateDocument(TAB0).catch(() => null);
  await sleep0(1200);
}
const TOL = args.tol || 0.01;
const EPS = 1e-6;

const parseSrc = (src) => {
  const recs = [];
  for (const ln of String(src || '').split(/\r?\n/)) {
    const p = ln.indexOf('||');
    if (p < 0) continue;
    let head, body;
    try {
      head = JSON.parse(ln.slice(0, p).trim());
      let bs = ln.slice(p + 2).trim();
      bs = bs.replace(/\|+\s*$/, '').trim();
      body = JSON.parse(bs);
    } catch (e) { continue; }
    recs.push({ type: head.type, id: head.id, body });
  }
  return recs;
};

const dist = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);
const isH = (s) => Math.abs(s.a[1] - s.b[1]) < EPS;
const isV = (s) => Math.abs(s.a[0] - s.b[0]) < EPS;
const pointOnSegInner = (p, s) => {
  if (isH(s)) {
    if (Math.abs(p[1] - s.a[1]) > EPS) return false;
    const lo = Math.min(s.a[0], s.b[0]), hi = Math.max(s.a[0], s.b[0]);
    return p[0] > lo + EPS && p[0] < hi - EPS;
  }
  if (isV(s)) {
    if (Math.abs(p[0] - s.a[0]) > EPS) return false;
    const lo = Math.min(s.a[1], s.b[1]), hi = Math.max(s.a[1], s.b[1]);
    return p[1] > lo + EPS && p[1] < hi - EPS;
  }
  return false;
};
const overlapLen = (A, B) => {
  if (isH(A) && isH(B) && Math.abs(A.a[1] - B.a[1]) < EPS) {
    const a0 = Math.min(A.a[0], A.b[0]), a1 = Math.max(A.a[0], A.b[0]);
    const b0 = Math.min(B.a[0], B.b[0]), b1 = Math.max(B.a[0], B.b[0]);
    return Math.max(0, Math.min(a1, b1) - Math.max(a0, b0));
  }
  if (isV(A) && isV(B) && Math.abs(A.a[0] - B.a[0]) < EPS) {
    const a0 = Math.min(A.a[1], A.b[1]), a1 = Math.max(A.a[1], A.b[1]);
    const b0 = Math.min(B.a[1], B.b[1]), b1 = Math.max(B.a[1], B.b[1]);
    return Math.max(0, Math.min(a1, b1) - Math.max(a0, b0));
  }
  return 0;
};
const crossInner = (A, B) => {
  if (isH(A) && isV(B)) {
    const y = A.a[1], x = B.a[0];
    const alo = Math.min(A.a[0], A.b[0]), ahi = Math.max(A.a[0], A.b[0]);
    const blo = Math.min(B.a[1], B.b[1]), bhi = Math.max(B.a[1], B.b[1]);
    return x > alo + EPS && x < ahi - EPS && y > blo + EPS && y < bhi - EPS;
  }
  if (isV(A) && isH(B)) return crossInner(B, A);
  return false;
};

const out = { tol: TOL };
try {
  await eda.sch_Document.waitForAllDocsConsistent();
  const src = await eda.sys_FileManager.getDocumentSource('active');
  out.sourceLen = String(src || '').length;
  const recs = parseSrc(src);
  const wires = [];
  const segs = [];
  const groupNets = {};
  for (const r of recs) {
    if (r.type === 'WIRE') wires.push({ id: String(r.id) });
    if (r.type === 'ATTR' && r.body && r.body.key === 'NET' && r.body.parentId) {
      (groupNets[String(r.body.parentId)] = groupNets[String(r.body.parentId)] || []).push(r.body.value);
    }
    if (r.type === 'LINE' && r.body && r.body.lineGroup) {
      const g = String(r.body.lineGroup);
      const a = [Number(r.body.startX), -Number(r.body.startY)];
      const b = [Number(r.body.endX), -Number(r.body.endY)];
      segs.push({ wid: g, idx: segs.length, a, b });
    }
  }
  const widSet = new Set(wires.map((w) => w.id));
  for (const s of segs) {
    if (!widSet.has(s.wid)) out.orphanLineGroups = (out.orphanLineGroups || 0) + 1;
    s.net = (groupNets[s.wid] || [''])[0];
  }
  out.counts = {
    wires: wires.length,
    lines: segs.length,
    groupsWithLines: new Set(segs.map((s) => s.wid)).size,
    multiLineGroups: [...new Set(segs.map((s) => s.wid))].filter((id) => segs.filter((s) => s.wid === id).length > 1).length,
  };
  // 每组多个 NET 名
  out.multiNetGroups = Object.entries(groupNets).filter(([, v]) => v.length > 1).map(([id, v]) => ({ id, nets: v }));
  // 正交检查
  out.nonOrthogonal = segs.filter((s) => !(isH(s) || isV(s))).map((s) => ({ wid: s.wid, a: s.a, b: s.b }));

  const overlap = { same: [], diff: [] }, tJ = { same: [], diff: [] }, endp = { same: [], diff: [] }, cross = { same: [], diff: [] };
  for (let i = 0; i < segs.length; i++) {
    for (let j = i + 1; j < segs.length; j++) {
      const A = segs[i], B = segs[j];
      const bucket = A.net === B.net ? 'same' : 'diff';
      if (A.wid !== B.wid) {
        const ol = overlapLen(A, B);
        if (ol > TOL) overlap[bucket].push({ aWire: A.wid, bWire: B.wid, aNet: A.net, bNet: B.net, overlapLen: +ol.toFixed(2), a: [A.a, A.b], b: [B.a, B.b] });
        for (const p of [A.a, A.b]) if (pointOnSegInner(p, B)) tJ[bucket].push({ hostWire: B.wid, hostNet: B.net, pointWire: A.wid, pointNet: A.net, at: p });
        for (const p of [B.a, B.b]) if (pointOnSegInner(p, A)) tJ[bucket].push({ hostWire: A.wid, hostNet: A.net, pointWire: B.wid, pointNet: B.net, at: p });
        if (crossInner(A, B)) cross[bucket].push({ aWire: A.wid, bWire: B.wid, aNet: A.net, bNet: B.net, a: [A.a, A.b], b: [B.a, B.b] });
      }
    }
  }
  // 端点-端点重合（不同 WIRE 组）
  const eps = [];
  for (const s of segs) { eps.push({ wid: s.wid, net: s.net, p: s.a, which: 'start' }); eps.push({ wid: s.wid, net: s.net, p: s.b, which: 'end' }); }
  for (let i = 0; i < eps.length; i++) for (let j = i + 1; j < eps.length; j++) {
    const A = eps[i], B = eps[j];
    if (A.wid === B.wid) continue;
    if (dist(A.p, B.p) < TOL) endp[A.net === B.net ? 'same' : 'diff'].push({ aWire: A.wid, aNet: A.net, aEnd: A.which, bWire: B.wid, bNet: B.net, bEnd: B.which, at: A.p });
  }
  out.overlap = { same: overlap.same.length, diff: overlap.diff.length, diffItems: overlap.diff.slice(0, 20) };
  out.tJunction = { same: tJ.same.length, diff: tJ.diff.length, diffItems: tJ.diff.slice(0, 20), sameItems: tJ.same.slice(0, 10) };
  out.endpoint = { same: endp.same.length, diff: endp.diff.length, items: endp.diff.slice(0, 20) };
  out.crossing = { same: cross.same.length, diff: cross.diff.length, items: cross.diff.slice(0, 20) };

  // 引脚接触：端点合法 / 中段非法
  const comps = (await eda.sch_PrimitiveComponent.getAll()) || [];
  const pins = [];
  for (const c of comps) {
    const cid = String(c.primitiveId);
    let ps = [];
    try { ps = (await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(cid)) || []; } catch (e) {}
    for (const p of ps) {
      if (p.x === undefined || p.y === undefined) continue;
      pins.push({ compId: cid, comp: String(c.name || c.designator || c.net || ''), pin: String(p.pinNumber), x: p.x, y: p.y });
    }
  }
  const pinOnEndpoint = [];
  const pinMid = [];
  for (const pin of pins) {
    const pt = [pin.x, pin.y];
    let atEnd = false, atMid = null;
    for (const s of segs) {
      if (dist(pt, s.a) <= TOL || dist(pt, s.b) <= TOL) atEnd = true;
      else if (pointOnSegInner(pt, s)) { if (!atMid) atMid = { wire: s.wid, net: s.net, segIdx: s.idx }; }
    }
    if (atEnd) pinOnEndpoint.push({ pin: pin.comp + '.' + pin.pin, at: pt });
    else if (atMid) pinMid.push({ pin: pin.comp + '.' + pin.pin, at: pt, ...atMid });
  }
  out.pins = { total: pins.length, endpointContacts: pinOnEndpoint.length, midContacts: pinMid.length, midItems: pinMid.slice(0, 30) };
} catch (e) { out.err = String((e && e.stack) || e).slice(0, 500); }
return out;
