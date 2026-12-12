/**
 * pin-endpoint.js —— 导线端点 ↔ 元件引脚 对位审计（只读）
 *
 * 回答：每根导线的两个端点，实际搭在哪个器件的哪个引脚上；
 *      有没有端点"跨接"了两个不同网络的引脚（静默短路）。
 *
 * 用法：lceda-pro invoke --session <sid> --code-file <abs>/scripts/audit/pin-endpoint.js
 *
 * 注意：本脚本已被 scripts/audit/wire-audit.js 取代（后者把引脚对位、线段压引脚、
 * 重叠/T接/交叉/端点重合/标签重叠 合为一次调用）。保留此文件仅为独立排查引脚用。
 */

const TOL = 0.6; // 端点与引脚坐标的容许偏差（原理图单位）

await eda.sch_Document.waitForAllDocsConsistent();

// ---------- 收集全部引脚 ----------
const comps = await eda.sch_PrimitiveComponent.getAll();
if (!comps) throw new Error('sch_PrimitiveComponent.getAll() returned null');

const pinPool = [];
const compRows = [];
for (const c of comps) {
  const id = c.getState_PrimitiveId();
  const name = String(c.getState_Name() || '');
  let des = null;
  try { des = c.getState_Designator ? c.getState_Designator() : null; } catch (e) {}
  // 只处理真器件（有位号）与电源/地符号（Name 为 +5V / GND / VCC*）
  const isPart = !!des;
  const isSymbol = !des && /^(GND|\+?\d+(\.\d+)?V|VCC|VDD|\+\d+V)/i.test(name);
  if (!isPart && !isSymbol) continue;

  let pins = [];
  try { pins = (await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(id)) || []; } catch (e) {}
  const tag = des || name;
  compRows.push({ id, tag, pinCount: pins.length });
  for (const p of pins) {
    if (p.x === undefined || p.y === undefined) continue;
    pinPool.push({
      compId: id, comp: tag,
      pinNumber: String(p.pinNumber),
      pinName: p.pinName,
      x: p.x, y: p.y,
      nc: p.noConnected === true,
    });
  }
}

// ---------- 收集导线端点 ----------
const rawWires = await eda.sch_PrimitiveWire.getAll() || [];
const wires = [];
for (const w of rawWires) {
  const L = w.getState_Line();
  if (!Array.isArray(L) || L.length < 4) continue;
  const pts = [];
  if (Array.isArray(L[0])) { for (const p of L) pts.push([p[0], p[1]]); }
  else { for (let i = 0; i + 1 < L.length; i += 2) pts.push([L[i], L[i + 1]]); }
  wires.push({ id: w.getState_PrimitiveId(), net: String(w.getState_Net() || ''), pts });
}

// ---------- 端点对位 ----------
const rows = [];
const bridges = [];
for (const w of wires) {
  const ends = [
    { which: 'start', p: w.pts[0] },
    { which: 'end', p: w.pts[w.pts.length - 1] },
  ];
  for (const e of ends) {
    const hits = pinPool
      .map((pin) => ({ pin, d: Math.hypot(pin.x - e.p[0], pin.y - e.p[1]) }))
      .filter((x) => x.d <= TOL)
      .sort((a, b) => a.d - b.d);
    rows.push({
      wire: w.id, net: w.net, which: e.which, at: e.p,
      hits: hits.map((h) => ({ comp: h.pin.comp, pin: h.pin.pinNumber, name: h.pin.pinName, nc: h.pin.nc, d: +h.d.toFixed(2) })),
    });
    // 同一端点命中多个不同器件 → 桥接
    const comps_ = [...new Set(hits.map((h) => h.pin.comp))];
    if (comps_.length > 1) {
      bridges.push({
        wire: w.id, net: w.net, which: e.which, at: e.p,
        comps: comps_,
        pins: hits.map((h) => ({ comp: h.pin.comp, pin: h.pin.pinNumber, d: +h.d.toFixed(2) })),
      });
    }
  }
}

// ---------- 网表侧的真实连接 ----------
const rawNl = await eda.sch_Netlist.getNetlist();
let netMap = {};
if (typeof rawNl === 'string' && rawNl.length) {
  const nl = JSON.parse(rawNl);
  for (const k of Object.keys(nl.components || {})) {
    const p = nl.components[k].props || {};
    const des = p['Designator'] || '?';
    for (const [pin, info] of Object.entries(nl.components[k].pinInfoMap || {})) {
      const net = (info || {}).net;
      if (!net) continue;
      (netMap[net] = netMap[net] || []).push(des + '.' + ((info || {}).number || pin));
    }
  }
  for (const n of Object.keys(netMap)) netMap[n].sort();
}

return {
  summary: {
    componentLike: compRows.length,
    partCount: compRows.filter((c) => !/^(GND|\+?\d+V|VCC)/i.test(c.tag)).length,
    pinTotal: pinPool.length,
    wireCount: wires.length,
    bridgeCount: bridges.length,
    endpointNoPin: rows.filter((r) => r.hits.length === 0).length,
    endpointMultiPin: rows.filter((r) => r.hits.length > 1).length,
  },
  bridges,
  endpointsWithoutPin: rows.filter((r) => r.hits.length === 0).map((r) => ({ wire: r.wire, net: r.net, which: r.which, at: r.at })),
  endpoints: rows,
  netMap,
};
