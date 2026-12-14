/**
 * region-dump.js —— 指定矩形区域内的「导线 + 引脚 + 器件」三联清单（只读）
 *
 * 用途：判定一根线的两端到底属于「正常接线 / 垃圾残留 / 重复接地」。
 *   - 导线：完整段数组（斜线段、回折段、零长段一眼可见）+ net
 *   - 引脚：坐标、pinName、noConnected、网表归属
 *   - 器件：位号、器件名、料号
 *
 * 用法: --code-file scripts/audit/region-dump.js --args '{"region":{"minX":795,"minY":330,"maxX":905,"maxY":390}}'
 */
const args = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const R = args.region || { minX: -1e9, minY: -1e9, maxX: 1e9, maxY: 1e9 };
const inR = (x, y) => x >= R.minX && x <= R.maxX && y >= R.minY && y <= R.maxY;

await eda.sch_Document.waitForAllDocsConsistent();

const rawNl = await eda.sch_Netlist.getNetlist();
const nl = typeof rawNl === 'string' && rawNl.length ? JSON.parse(rawNl) : { components: {} };
const pinNet = {};
for (const k of Object.keys(nl.components || {})) {
  const c = nl.components[k];
  const des = (c.props && c.props.Designator) || k;
  for (const [pin, info] of Object.entries(c.pinInfoMap || {})) {
    const net = (info || {}).net;
    if (!net) continue;
    pinNet[des + '.' + String((info || {}).number ?? pin)] = net;
  }
}

const toSegs = (line) => {
  if (!Array.isArray(line)) return [];
  if (Array.isArray(line[0])) return line.map((p) => [p[0], p[1], p[2], p[3]]);
  const out = [];
  for (let i = 0; i + 3 < line.length; i += 2) out.push([line[i], line[i + 1], line[i + 2], line[i + 3]]);
  return out;
};

// ---- 导线 ----
const wires = ((await eda.sch_PrimitiveWire.getAll()) || []).map((w) => {
  const segs = toSegs(w.getState_Line());
  return { id: w.getState_PrimitiveId(), net: String(w.getState_Net() || ''), segs };
});
const hitWires = wires.filter((w) => w.segs.some((s) => inR(s[0], s[1]) || inR(s[2], s[3])));

// ---- 引脚 ----
const comps = (await eda.sch_PrimitiveComponent.getAll()) || [];
const pinRows = [];
const compRows = [];
for (const c of comps) {
  const id = c.getState_PrimitiveId();
  let des = null;
  try { des = c.getState_Designator(); } catch (e) {}
  const name = String(c.getState_Name() || '');
  const tag = des || name;
  let pins = [];
  try { pins = (await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(id)) || []; } catch (e) {}
  const near = pins.filter((p) => p.x !== undefined && inR(p.x, p.y));
  if (near.length) compRows.push({ id, tag, name });
  for (const p of pins) {
    if (p.x === undefined || !inR(p.x, p.y)) continue;
    const key = tag + '.' + String(p.pinNumber);
    pinRows.push({
      comp: tag, pin: String(p.pinNumber), pinName: p.pinName,
      x: p.x, y: p.y, nc: p.noConnected === true, net: pinNet[key] || null,
    });
  }
}

// 孤儿段特征：斜线（dx 与 dy 同时非 0）、零长、回折（共线反向）
const classify = (s) => {
  const dx = s[2] - s[0], dy = s[3] - s[1];
  if (dx === 0 && dy === 0) return 'ZERO';
  if (dx !== 0 && dy !== 0) return 'DIAGONAL';
  return 'ORTHO';
};
for (const w of hitWires) {
  w.segKinds = w.segs.map(classify);
  w.badSegs = w.segKinds.map((k, i) => (k === 'ORTHO' ? null : { idx: i, kind: k, seg: w.segs[i] })).filter(Boolean);
  const xs = w.segs.flatMap((s) => [s[0], s[2]]), ys = w.segs.flatMap((s) => [s[1], s[3]]);
  w.bbox = { minX: Math.min(...xs), minY: Math.min(...ys), maxX: Math.max(...xs), maxY: Math.max(...ys) };
}

return {
  region: R,
  wireCount: hitWires.length,
  pinCount: pinRows.length,
  wires: hitWires,
  pins: pinRows.sort((a, b) => (a.comp + a.pin).localeCompare(b.comp + b.pin)),
  comps: compRows,
};
