/**
 * wire-audit.js —— 原理图导线几何 + 网络标签重叠 只读审计
 *
 * 用途：在用户/Agent 改动过导线、标签、器件之后，一次性回答四个问题
 *   1. 导线之间是否共线重叠（同网络 / 异网络）
 *   2. 是否有导线端点落在另一根导线的中段（T 接 → 会产生意外连通）
 *   3. 是否有异网络导线交叉（视觉问题，且埋下短路的伏笔）
 *   4. 网络标签（Global Net Name）是否被导线压住、是否悬空
 *
 * 只读：不调用任何 add / remove / modify / update 类接口。
 * 用法：
 *   lceda-pro invoke --session <sid> --code-file <abs-path>/scripts/audit/wire-audit.js
 * 输出：{"ok":true,"value":{...}}，value 见文件末尾 buildResult()
 *
 * 已知局限（不要当成精确结论）：
 *   - 标签没有包围盒字段，文字框是按 字号 × 字符数 估算的（宽 0.6×字号/字符，高 1.2×字号）
 *   - 旋转只按 0 / 90 度处理，其他角度仍按 0 度估算，会偏
 *   - 交叉判定不含共线场景（共线走 overlap 分支）
 */

const EPS = 1e-6;

// 可选：指定目标页（--args '{"pageUuid":"...","projectId":"..."}'），避免采到当前默认激活的其他页
const __args = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
if (__args.pageUuid && __args.projectId) {
  const sleep0 = (ms) => new Promise((r) => setTimeout(r, ms));
  const TAB0 = String(__args.pageUuid) + '@' + String(__args.projectId);
  await eda.dmt_EditorControl.openDocument(String(__args.pageUuid)).catch(() => null);
  await eda.dmt_EditorControl.waitForDocumentReady(TAB0, 20000).catch(() => null);
  await eda.dmt_EditorControl.activateDocument(TAB0).catch(() => null);
  await sleep0(1200);
}

// ---------- 基础几何 ----------
const cross = (o, a, b) => (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]);
const dist = (p, q) => Math.hypot(p[0] - q[0], p[1] - q[1]);
const segLen = (s) => dist(s.a, s.b);

const isCollinear = (s1, s2) =>
  Math.abs(cross(s1.a, s1.b, s2.a)) < EPS && Math.abs(cross(s1.a, s1.b, s2.b)) < EPS;

// 点是否落在段内（不含两端点，用于 T 接判定）
const pointOnSegInner = (p, s) => {
  if (Math.abs(cross(s.a, s.b, p)) > EPS) return false;
  const dx = s.b[0] - s.a[0], dy = s.b[1] - s.a[1];
  const len2 = dx * dx + dy * dy;
  if (len2 === 0) return false;
  const t = ((p[0] - s.a[0]) * dx + (p[1] - s.a[1]) * dy) / len2;
  return t > EPS && t < 1 - EPS;
};

// 点在段上的参数 t（0..1）
const paramOnSeg = (p, s) => {
  const dx = s.b[0] - s.a[0], dy = s.b[1] - s.a[1];
  const len2 = dx * dx + dy * dy;
  if (len2 === 0) return 0;
  return ((p[0] - s.a[0]) * dx + (p[1] - s.a[1]) * dy) / len2;
};

// 共线重叠长度
const overlapLength = (s1, s2) => {
  const ts = [paramOnSeg(s2.a, s1), paramOnSeg(s2.b, s1)];
  const lo = Math.max(0, Math.min(...ts));
  const hi = Math.min(1, Math.max(...ts));
  if (hi <= lo + EPS) return 0;
  return (hi - lo) * segLen(s1);
};

// 严格内部相交（四条边方向相反）
const segCrossInner = (A, B) => {
  const d1 = cross(A.a, A.b, B.a), d2 = cross(A.a, A.b, B.b);
  const d3 = cross(B.a, B.b, A.a), d4 = cross(B.a, B.b, A.b);
  const opposite = (x, y) => (x > EPS && y < -EPS) || (x < -EPS && y > EPS);
  return opposite(d1, d2) && opposite(d3, d4);
};

// 点到线段最短距离
const distPointSeg = (p, s) => {
  const dx = s.b[0] - s.a[0], dy = s.b[1] - s.a[1];
  const len2 = dx * dx + dy * dy;
  if (len2 === 0) return dist(p, s.a);
  let t = ((p[0] - s.a[0]) * dx + (p[1] - s.a[1]) * dy) / len2;
  t = Math.max(0, Math.min(1, t));
  return Math.hypot(p[0] - (s.a[0] + t * dx), p[1] - (s.a[1] + t * dy));
};

// 线段与轴对齐矩形是否相交（含端点在内部）
const segRectHit = (s, r) => {
  const inside = (p) => p[0] > r.x0 && p[0] < r.x1 && p[1] > r.y0 && p[1] < r.y1;
  if (inside(s.a) || inside(s.b)) return true;
  // 与 4 条边求交
  const edges = [
    { a: [r.x0, r.y0], b: [r.x1, r.y0] },
    { a: [r.x1, r.y0], b: [r.x1, r.y1] },
    { a: [r.x1, r.y1], b: [r.x0, r.y1] },
    { a: [r.x0, r.y1], b: [r.x0, r.y0] },
  ];
  for (const e of edges) {
    if (segCrossInner(s, e)) return true;
    // 线段端点落在边中间，或边端点落在线段中间
    if (pointOnSegInner(s.a, e) || pointOnSegInner(s.b, e)) return true;
    if (pointOnSegInner(e.a, s) || pointOnSegInner(e.b, s)) return true;
  }
  return false;
};

// ---------- 读数据 ----------
await eda.sch_Document.waitForAllDocsConsistent();

const rawWires = await eda.sch_PrimitiveWire.getAll();
if (!rawWires) throw new Error('sch_PrimitiveWire.getAll() returned null');

const toPts = (L) => {
  if (!Array.isArray(L)) return null;
  if (L.length && Array.isArray(L[0])) return L.map((p) => [p[0], p[1]]);
  const out = [];
  for (let i = 0; i + 1 < L.length; i += 2) out.push([L[i], L[i + 1]]);
  return out;
};

// 元数据仍从 getAll() 取（rawWireCount / API segCount / net 回退）；
// 几何一律读源数据 LINE，避免分支 WIRE 组被 getAll().line 伪斜线污染（E27）。
const badShape = [];
let rawSegCount = 0;
const rawNetById = {};
for (const w of rawWires) {
  const id = w.getState_PrimitiveId();
  rawNetById[id] = String(w.getState_Net() || '');
  let line = null;
  try { line = w.getState_Line(); } catch (e) { badShape.push({ id, err: e.message }); continue; }
  const pts = toPts(line);
  if (!pts || pts.length < 2) { badShape.push({ id, raw: line }); continue; }
  rawSegCount += pts.length - 1;
}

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

const src = await eda.sys_FileManager.getDocumentSource('active');
const recs = parseSrc(src);
const srcWireIds = [];
const groupNets = {};
const srcLines = [];
for (const r of recs) {
  if (r.type === 'WIRE') srcWireIds.push(String(r.id));
  else if (r.type === 'ATTR' && r.body && r.body.key === 'NET' && r.body.parentId) {
    const id = String(r.body.parentId);
    (groupNets[id] = groupNets[id] || []).push(r.body.value);
  } else if (r.type === 'LINE' && r.body && r.body.lineGroup) {
    srcLines.push({
      wid: String(r.body.lineGroup),
      a: [Number(r.body.startX), -Number(r.body.startY)],
      b: [Number(r.body.endX), -Number(r.body.endY)],
    });
  }
}
if (!srcWireIds.length && rawWires.length) throw new Error('SOURCE_WIRE_EMPTY rawWires=' + rawWires.length);

const wires = srcWireIds.map((id) => ({
  id,
  net: (groupNets[id] && groupNets[id][0]) || rawNetById[id] || '',
}));
const wireNetById = {};
for (const w of wires) wireNetById[w.id] = w.net;

// 拆段：一个 LINE 记录就是一段真实几何，不再把分支组拼成折线链
const segs = [];
for (const l of srcLines) {
  segs.push({ wid: l.wid, net: wireNetById[l.wid] || '', idx: segs.length, a: l.a, b: l.b });
}

// 每组的节点度数：degree 1=端子、2=折点/续接、>=3=分支节点（合法接线点）
const wireGroups = new Map();
for (const w of wires) wireGroups.set(w.id, { id: w.id, net: w.net, segs: [], nodes: new Map() });
for (const s of segs) {
  const g = wireGroups.get(s.wid);
  if (!g) continue;
  g.segs.push(s);
  for (const p of [s.a, s.b]) {
    const key = p[0] + ',' + p[1];
    let n = g.nodes.get(key);
    if (!n) { n = { p, degree: 0, incident: [] }; g.nodes.set(key, n); }
    n.degree += 1;
    n.incident.push(s);
  }
}
// ---------- 两两检测 ----------
const overlap = { same: [], diff: [] };
const tJunction = { same: [], diff: [] };
const crossing = { same: [], diff: [] };

for (let i = 0; i < segs.length; i++) {
  for (let j = i + 1; j < segs.length; j++) {
    const A = segs[i], B = segs[j];
    if (A.wid === B.wid) continue;                    // 同一根导线的相邻段不计
    const sameNet = A.net === B.net;
    const bucket = sameNet ? 'same' : 'diff';

    if (isCollinear(A, B)) {
      const len = overlapLength(A, B);
      if (len > 0.01) {
        overlap[bucket].push({
          aWire: A.wid, aNet: A.net, aSeg: A.idx, aLine: [A.a, A.b],
          bWire: B.wid, bNet: B.net, bSeg: B.idx, bLine: [B.a, B.b],
          overlapLen: +len.toFixed(2),
        });
      }
      continue;
    }

    // T 接：任一方的端点落在另一方中段
    for (const p of [B.a, B.b]) {
      if (pointOnSegInner(p, A)) {
        tJunction[bucket].push({
          hostWire: A.wid, hostNet: A.net, pointWire: B.wid, pointNet: B.net, at: p,
        });
      }
    }
    for (const p of [A.a, A.b]) {
      if (pointOnSegInner(p, B)) {
        tJunction[bucket].push({
          hostWire: B.wid, hostNet: B.net, pointWire: A.wid, pointNet: A.net, at: p,
        });
      }
    }

    if (segCrossInner(A, B)) {
      crossing[bucket].push({
        aWire: A.wid, aNet: A.net, aLine: [A.a, A.b],
        bWire: B.wid, bNet: B.net, bLine: [B.a, B.b],
      });
    }
  }
}

// ---------- 端点-端点重合（异网络端点同坐标 = 静默连通，最容易漏）----------
const endpointHit = { same: [], diff: [] };
const allEndpoints = [];
for (const g of wireGroups.values()) {
  for (const n of g.nodes.values()) {
    allEndpoints.push({ wid: g.id, net: g.net, p: n.p, which: n.degree === 1 ? 'terminal' : 'node', degree: n.degree });
  }
}
for (let i = 0; i < allEndpoints.length; i++) {
  for (let j = i + 1; j < allEndpoints.length; j++) {
    const A = allEndpoints[i], B = allEndpoints[j];
    if (A.wid === B.wid) continue;
    if (dist(A.p, B.p) < 0.01) {
      const bucket = A.net === B.net ? 'same' : 'diff';
      endpointHit[bucket].push({
        aWire: A.wid, aNet: A.net, aEnd: A.which,
        bWire: B.wid, bNet: B.net, bEnd: B.which,
        at: A.p,
      });
    }
  }
}

// ---------- 引脚池 ----------
const PIN_TOL = 0.3; // 引脚与线段的接触容差（原理图单位）
const compsAll = (await eda.sch_PrimitiveComponent.getAll()) || [];
const pins = [];
for (const c of compsAll) {
  const cid = c.getState_PrimitiveId();
  const cname = String(c.getState_Name() || '');
  let des = null;
  try { des = c.getState_Designator ? c.getState_Designator() : null; } catch (e) {}
  const isSymbol = !des && /^(GND|\+?\d+(\.\d+)?V|VCC|VDD)/i.test(cname);
  const tag = des || (isSymbol ? cname : null);
  if (!tag) continue;
  let ps = [];
  try { ps = (await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(cid)) || []; } catch (e) {}
  for (const p of ps) {
    if (p.x === undefined || p.y === undefined) continue;
    pins.push({
      compId: cid, comp: tag, isSymbol,
      pin: String(p.pinNumber), pinName: p.pinName,
      x: p.x, y: p.y, nc: p.noConnected === true,
    });
  }
}

// ---------- 折线中间折点压住引脚（最隐蔽的静默短路）----------
// 真实几何口径（与 wire-graph-audit 一致）：单段线只看两端点；
// 多 LINE 的分支组把每个段端点都当合法接线点；只有线段中段压引脚才算 midCross。
const pinContact = [];
for (const pin of pins) {
  const p = [pin.x, pin.y];
  for (const g of wireGroups.values()) {
    let legit = false;
    for (const n of g.nodes.values()) {
      const endpointIsLegit = g.segs.length > 1 || n.degree === 1;
      if (endpointIsLegit && dist(p, n.p) <= PIN_TOL) { legit = true; break; }
    }
    if (legit) continue; // 正常接线，由 endpointPin 统计
    let best = null;
    for (const s of g.segs) {
      const d = distPointSeg(p, s);
      if (d <= PIN_TOL && (!best || d < best.d)) best = { d, s };
    }
    if (!best) continue;
    pinContact.push({
      wire: g.id, wireNet: g.net, segIdx: best.s.idx,
      pin: pin.comp + '.' + pin.pin, pinName: pin.pinName,
      isSymbol: pin.isSymbol, at: [pin.x, pin.y], dist: +best.d.toFixed(2),
      atBend: false,
    });
  }
}

// ---------- 网络标签 ----------
const allAttrs = await eda.sch_PrimitiveAttribute.getAll();
const labelAttrs = (allAttrs || []).filter((a) => String(a.getState_Key()) === 'Global Net Name');

const labelRows = [];
for (const a of labelAttrs) {
  const net = String(a.getState_Value() || '');
  let x = null, y = null, rot = 0, fs = 0, align = null;
  try { x = a.getState_X(); y = a.getState_Y(); } catch (e) {}
  try { rot = a.getState_Rotation() || 0; } catch (e) {}
  try { fs = a.getState_FontSize() || 0; } catch (e) {}
  try { align = a.getState_AlignMode(); } catch (e) {}
  if (x === null || y === null) continue;

  const anchor = [x, y];

  // 父图元（电源/地符号本体）坐标 —— 电气意义上"贴在哪根线上"看这个
  // 注意：attribute 自身的 X/Y 是文字标注位置，与电气锚点不同，不能用它判悬空
  let px = null, py = null, parentName = null;
  try {
    const pid = a.getState_ParentPrimitiveId();
    const c = await eda.sch_PrimitiveComponent.get(pid);
    if (c) {
      px = c.getState_X(); py = c.getState_Y();
      parentName = c.getState_Name();
    }
  } catch (e) {}

  // 文字锚点到所有线段的最短距离（视觉参考）
  let nearest = null;
  for (const s of segs) {
    const d = distPointSeg(anchor, s);
    if (!nearest || d < nearest.d) nearest = { d, wire: s.wid, net: s.net };
  }

  // 电气距离：符号本体到最近导线
  let elec = null;
  if (px !== null && py !== null) {
    for (const s of segs) {
      const d = distPointSeg([px, py], s);
      if (!elec || d < elec.d) elec = { d, wire: s.wid, net: s.net };
    }
  }

  // 估算文字框（粗判）
  const ch = Math.max(1, net.length);
  const w = ch * (fs || 10) * 0.6;
  const h = (fs || 10) * 1.2;
  const vertical = Math.abs(((rot % 180) + 180) % 180 - 90) < 45;
  const halfW = (vertical ? h : w) / 2;
  const halfH = (vertical ? w : h) / 2;
  const rect = { x0: x - halfW, x1: x + halfW, y0: y - halfH, y1: y + halfH };

  const hits = [];
  for (const s of segs) {
    if (segRectHit(s, rect)) {
      hits.push({ wire: s.wid, net: s.net, sameNet: s.net === net });
    }
  }

  labelRows.push({
    labelId: a.getState_PrimitiveId(),
    net, x, y, px, py, parentName, rot, fontSize: fs, align,
    nearestDist: nearest ? +nearest.d.toFixed(2) : null,
    nearestWire: nearest ? nearest.wire : null,
    nearestWireNet: nearest ? nearest.net : null,
    electricalDist: elec ? +elec.d.toFixed(2) : null,
    electricalWire: elec ? elec.wire : null,
    electricalNet: elec ? elec.net : null,
    rectHits: hits,
    rectHitCount: hits.length,
    rectHitDiffNet: hits.filter((h) => !h.sameNet).length,
  });
}

// ---------- 网络 → 引脚 映射（判断逻辑连接是否变动的唯一依据）----------
const rawNl = await eda.sch_Netlist.getNetlist();
let netMap = null, compCount = null, nlError = null;
if (typeof rawNl === 'string' && rawNl.length) {
  const nl = JSON.parse(rawNl);
  const comps = nl.components || {};
  compCount = Object.keys(comps).length;
  netMap = {};
  for (const k of Object.keys(comps)) {
    const p = comps[k].props || {};
    const des = p['Designator'] || '?';
    const pim = comps[k].pinInfoMap || {};
    for (const pin of Object.keys(pim)) {
      const info = pim[pin] || {};
      const net = info.net;
      if (!net) continue;
      const key = des + '.' + (info.number || pin);
      (netMap[net] = netMap[net] || []).push(key);
    }
  }
  for (const n of Object.keys(netMap)) netMap[n].sort();
} else {
  nlError = 'sch_Netlist.getNetlist() 返回空 —— 大概率是会话/文档上下文不匹配，换以该文档为主的会话重试';
}

// ---------- 导线 net 字段 vs 网表网络（两者可以背离，这是关键证据）----------
const declaredNet = {};
for (const w of wires) {
  if (!w.net) continue;
  (declaredNet[w.net] = declaredNet[w.net] || []).push(w.id);
}
const wireNetVsNetlist = { declaredButMissing: [], emptyNetWires: [] };
if (netMap) {
  for (const n of Object.keys(declaredNet)) {
    if (!(n in netMap)) wireNetVsNetlist.declaredButMissing.push({ net: n, wires: declaredNet[n] });
  }
  for (const w of wires) if (!w.net) wireNetVsNetlist.emptyNetWires.push(w.id);
}

// ---------- 端点命中引脚 + 每根导线"碰到的引脚名集合" ----------
const endpointPin = [];
for (const g of wireGroups.values()) {
  for (const n of g.nodes.values()) {
    for (const pin of pins) {
      if (dist([pin.x, pin.y], n.p) <= PIN_TOL) {
        endpointPin.push({
          wire: g.id, net: g.net, which: n.degree === 1 ? 'terminal' : (n.degree === 2 ? 'pass' : 'branch'),
          pin: pin.comp + '.' + pin.pin, pinName: pin.pinName,
          isSymbol: pin.isSymbol, at: n.p,
        });
      }
    }
  }
}

// 一根导线若同时碰到多个不同引脚名的引脚，极可能把多个网络并到一起
const touchMap = {};
for (const t of endpointPin) {
  if (t.isSymbol) continue; // 电源/地符号引脚名固定为 Pin1，不参与"跨网络"判断
  const k = t.wire;
  (touchMap[k] = touchMap[k] || { wire: k, net: t.net, names: [], pins: [] });
  touchMap[k].pins.push({ ref: t.pin, name: t.pinName, how: 'end' });
}
for (const t of pinContact) {
  if (t.isSymbol) continue;
  const k = t.wire;
  (touchMap[k] = touchMap[k] || { wire: k, net: t.net, names: [], pins: [] });
  touchMap[k].pins.push({ ref: t.pin, name: t.pinName, how: t.atBend ? 'bend' : 'mid' });
}
const suspectMerge = [];
for (const k of Object.keys(touchMap)) {
  const row = touchMap[k];
  const nameSet = [...new Set(row.pins.map((x) => x.name).filter(Boolean))];
  row.names = nameSet;
  row.howManyNames = nameSet.length;
  // 引脚名不同且数量 >=2 → 嫌疑把不同网络并在一起
  if (nameSet.length >= 2) {
    suspectMerge.push({
      wire: row.wire, net: row.net, pinNames: nameSet,
      pins: row.pins,
    });
  }
}

// ---------- 差分对 / 极性互斥短路（硬判据，不依赖几何）----------
// 同一网络内同时出现 D+ 与 D-（或 CC1 与 CC2）引脚 —— 必然是短路，无例外。
const FAMILY = [
  { id: 'USB_D_PAIR', pos: /^(DP|D\+)/i, neg: /^(DN|DM|D-)/i, note: 'USB D+ / D-' },
  { id: 'USB_CC', pos: /^CC1$/i, neg: /^CC2$/i, note: 'Type-C CC1 / CC2' },
];
const pinNameByRef = {};
for (const p of pins) pinNameByRef[p.comp + '.' + p.pin] = p.pinName;
const diffShort = [];
if (netMap) {
  for (const n of Object.keys(netMap)) {
    const members = netMap[n].map((ref) => ({ ref, name: pinNameByRef[ref] || '' }));
    for (const f of FAMILY) {
      const P = members.filter((m) => f.pos.test(m.name));
      const N = members.filter((m) => f.neg.test(m.name));
      if (P.length && N.length) {
        diffShort.push({ net: n, family: f.id, note: f.note, positive: P, negative: N });
      }
    }
  }
}

// ---------- 汇总 ----------
const dangling = labelRows.filter((r) => {
  const d = r.electricalDist !== null ? r.electricalDist : r.nearestDist;
  return d === null || d > 1;
});
const labelDiffHits = labelRows.filter((r) => r.rectHitDiffNet > 0);

return {
  doc: {
    wireCount: wires.length,
    rawWireCount: rawWires.length,
    segCount: rawSegCount,
    sourceSegCount: segs.length,
    geometrySource: 'source-LINE',
    badShape,
    componentCount: compCount,
    netCount: netMap ? Object.keys(netMap).length : null,
    netlistError: nlError,
  },
  overlap: { sameCount: overlap.same.length, diffCount: overlap.diff.length, same: overlap.same.slice(0, 20), diff: overlap.diff.slice(0, 20) },
  tJunction: { sameCount: tJunction.same.length, diffCount: tJunction.diff.length, same: tJunction.same.slice(0, 20), diff: tJunction.diff.slice(0, 20) },
  endpoint: { sameCount: endpointHit.same.length, diffCount: endpointHit.diff.length, diff: endpointHit.diff.slice(0, 40) },
  pins: {
    pinTotal: pins.length,
    midCrossCount: pinContact.length,
    midCross: pinContact.slice(0, 60),
    suspectMergeCount: suspectMerge.length,
    suspectMerge: suspectMerge.slice(0, 20),
  },
  crossing: { sameCount: crossing.same.length, diffCount: crossing.diff.length, diff: crossing.diff.slice(0, 40), same: crossing.same.slice(0, 10) },
  labels: {
    count: labelRows.length,
    danglingCount: dangling.length,
    dangling: dangling.map((r) => ({ net: r.net, px: r.px, py: r.py, electricalDist: r.electricalDist })),
    diffNetRectHitCount: labelDiffHits.length,
    diffNetRectHits: labelDiffHits.map((r) => ({ net: r.net, x: r.x, y: r.y, hits: r.rectHits.filter((h) => !h.sameNet) })),
    rows: labelRows,
  },
  wireNetVsNetlist,
  diffPairShort: { count: diffShort.length, items: diffShort },
  netMap,
};
