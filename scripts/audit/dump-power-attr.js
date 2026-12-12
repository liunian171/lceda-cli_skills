// dump-power-attr.js —— 导出电源/地符号的网络名属性归属，定位「电源对地短路」根因
// 用法：invoke --code-file dump-power-attr.js
// 输出：所有 Global Net Name / Name 属性 → parent 线 id、值、坐标；以及这些 parent 线的几何
const wires = await eda.sch_PrimitiveWire.getAll();
const attrs = await eda.sch_PrimitiveAttribute.getAll();

const segOf = (w) => {
  let line = w.getState_Line ? w.getState_Line() : (w.line || w.segments || []);
  if (Array.isArray(line) && line.length && typeof line[0] === 'number') line = [line];
  return (line || []).map((s) => s.slice(0, 4));
};
const netOf = (w) => { try { return w.getState_Net ? w.getState_Net() : (w.net || ''); } catch (e) { return ''; } };
const idOf = (w) => w.primitiveId || w.id;

const wireById = {};
const rows = [];
for (const w of wires) {
  const id = idOf(w);
  const segs = segOf(w);
  wireById[id] = { id, net: netOf(w), segs };
  rows.push(wireById[id]);
}

// 电源/地类属性：key 含 Net 或 Name
const powerAttrs = [];
for (const a of attrs) {
  const k = a.key || a.name || '';
  if (!/Name/i.test(k)) continue;
  const parent = a.parentPrimitiveId || '';
  if (!parent) continue;
  const w = wireById[parent];
  powerAttrs.push({
    pid: a.primitiveId, key: k, value: a.value, x: a.x, y: a.y,
    parent, parentNet: w ? w.net : null, parentSegs: w ? w.segs.length : null,
    parentGeom: w ? JSON.stringify(w.segs) : null,
  });
}

// 按 parent 聚合：一根线挂多个网名 = 一名多网
const byParent = {};
for (const p of powerAttrs) {
  (byParent[p.parent] = byParent[p.parent] || []).push(p.value);
}
const multi = Object.entries(byParent)
  .filter(([, vs]) => new Set(vs).size > 1)
  .map(([pid, vs]) => ({ pid, names: vs, net: wireById[pid] ? wireById[pid].net : null, geom: wireById[pid] ? wireById[pid].segs : null }));

// 目标网络的关键线：net 为 GND / +5V / DP4 / DM4 的线
const focusNets = ['GND', '+5V', 'DP4', 'DM4', 'GND1', 'VCC'];
const focus = rows.filter((r) => focusNets.includes(r.net));

return {
  wireCount: rows.length,
  attrCount: powerAttrs.length,
  multiNameWires: multi,
  focusWires: focus,
  // 所有电源类名字的分布（便于看 GND/+5V 各挂在哪根线上）
  byValue: powerAttrs.reduce((m, p) => { (m[p.value] = m[p.value] || []).push(p.parent); return m; }, {}),
};
