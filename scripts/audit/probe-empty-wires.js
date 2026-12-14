/**
 * probe-empty-wires.js —— 无名导线（net == ''）的用途普查（只读）
 *
 * 回答三件事：
 *   1. 这根线两端到底搭在哪些引脚上（含引脚功能名 pinName）
 *   2. 它是否已经进网表（以 EDA 自动名 $1N<wireId> 出现则「已连通未命名」，
 *      完全不出现则「连不到任何引脚 / 孤立线」）
 *   3. 该器件本身是什么（位号 + 器件名 + 封装），给命名提供语义依据
 *
 * 关键认知：net 为空 ≠ 悬空。EDA 会给未命名的连通网络自动取名 $1N<首根导线 id>，
 * 所以「netMap 里有 $1Nxxx 且成员是这根线两端的引脚」才是命名任务的真实范围。
 *
 * 用法: --code-file scripts/audit/probe-empty-wires.js [--args '{"ids":[...]}']
 */
const args = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const TOL = 0.6;

await eda.sch_Document.waitForAllDocsConsistent();

// ---------- 网表 ----------
const rawNl = await eda.sch_Netlist.getNetlist();
const nl = typeof rawNl === 'string' && rawNl.length ? JSON.parse(rawNl) : { components: {} };
const netMap = {};
const pinNet = {}; // 'DES.pin' -> net
for (const k of Object.keys(nl.components || {})) {
  const c = nl.components[k];
  const des = (c.props && c.props.Designator) || k;
  for (const [pin, info] of Object.entries(c.pinInfoMap || {})) {
    const net = (info || {}).net;
    if (!net) continue;
    const num = String((info || {}).number ?? pin);
    (netMap[net] = netMap[net] || []).push(des + '.' + num);
    pinNet[des + '.' + num] = net;
  }
}
for (const n of Object.keys(netMap)) netMap[n].sort();

// ---------- 器件 ----------
const comps = (await eda.sch_PrimitiveComponent.getAll()) || [];
const compInfo = {};
const pinPool = [];
for (const c of comps) {
  const id = c.getState_PrimitiveId();
  let des = null;
  try { des = c.getState_Designator(); } catch (e) {}
  const name = String(c.getState_Name() || '');
  const tag = des || name;
  compInfo[tag] = { id, designator: des, name, };
  try { compInfo[tag].device = c.getState_DeviceName ? c.getState_DeviceName() : null; } catch (e) {}
  try { compInfo[tag].supplier = c.getState_SupplierPart ? c.getState_SupplierPart() : null; } catch (e) {}
  let pins = [];
  try { pins = (await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(id)) || []; } catch (e) {}
  for (const p of pins) {
    if (p.x === undefined) continue;
    pinPool.push({
      comp: tag, pinNumber: String(p.pinNumber), pinName: p.pinName,
      x: p.x, y: p.y, nc: p.noConnected === true,
    });
  }
}

// ---------- 导线 ----------
const toPts = (line) => {
  if (!Array.isArray(line)) return [];
  if (Array.isArray(line[0])) return line.map((p) => [p[0], p[1]]);
  const out = [];
  for (let i = 0; i + 1 < line.length; i += 2) out.push([line[i], line[i + 1]]);
  return out;
};
const rawWires = (await eda.sch_PrimitiveWire.getAll()) || [];
const empty = rawWires
  .map((w) => ({ id: w.getState_PrimitiveId(), net: String(w.getState_Net() || ''), pts: toPts(w.getState_Line()) }))
  .filter((w) => !w.net && (!args.ids || args.ids.includes(w.id)));

const report = [];
for (const w of empty) {
  if (!w.pts.length) { report.push({ id: w.id, note: 'NO_GEOMETRY' }); continue; }
  const ends = [{ which: 'start', p: w.pts[0] }, { which: 'end', p: w.pts[w.pts.length - 1] }];
  const hits = [];
  for (const e of ends) {
    const near = pinPool
      .map((pin) => ({ pin, d: Math.hypot(pin.x - e.p[0], pin.y - e.p[1]) }))
      .filter((x) => x.d <= TOL)
      .sort((a, b) => a.d - b.d);
    for (const n of near) {
      hits.push({
        which: e.which, at: e.p, d: +n.d.toFixed(2),
        comp: n.pin.comp, pin: n.pin.pinNumber, pinName: n.pin.pinName, nc: n.pin.nc,
        curNet: pinNet[n.pin.comp + '.' + n.pin.pinNumber] || null,
      });
    }
  }
  const autoNet = Object.keys(netMap).filter((n) => /^\$1N/.test(n) && netMap[n].some((m) => hits.some((h) => h.comp + '.' + h.pin === m)));
  const xs = w.pts.map((p) => p[0]); const ys = w.pts.map((p) => p[1]);
  report.push({
    id: w.id, net: '', segCount: w.pts.length - 1,
    bbox: { minX: Math.min(...xs), minY: Math.min(...ys), maxX: Math.max(...xs), maxY: Math.max(...ys) },
    zeroLen: w.pts.every((p) => p[0] === w.pts[0][0] && p[1] === w.pts[0][1]),
    hits, autoNets: autoNet,
    autoNetMembers: autoNet.map((n) => ({ net: n, members: netMap[n] })),
    verdict: hits.length === 0 ? 'ORPHAN(端点无引脚)' : (autoNet.length ? 'CONNECTED_UNNAMED' : 'CONNECTED_NO_NET?'),
    connectedComps: [...new Set(hits.map((h) => h.comp))],
  });
}

return {
  summary: {
    emptyWireCount: empty.length,
    orphan: report.filter((r) => r.verdict && r.verdict.startsWith('ORPHAN')).length,
    connectedUnnamed: report.filter((r) => r.verdict === 'CONNECTED_UNNAMED').length,
    autoNets: Object.keys(netMap).filter((n) => /^\$1N/.test(n)).length,
    totalNets: Object.keys(netMap).length,
    pinConnTotal: Object.values(netMap).reduce((s, x) => s + x.length, 0),
  },
  autoNetMap: Object.fromEntries(Object.entries(netMap).filter(([k]) => /^\$1N/.test(k))),
  report,
  compInfo,
};
