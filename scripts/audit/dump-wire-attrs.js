// dump-wire-attrs.js —— 查某根导线的全部属性全字段 + 完整几何，用于定位「一根线挂多个网名」
// 用法：invoke --code-file dump-wire-attrs.js --args '{"ids":["e1664"]}'
const args = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const ids = args.ids || [];

const wires = await eda.sch_PrimitiveWire.getAll();
const attrs = await eda.sch_PrimitiveAttribute.getAll();

// line 是扁平数组 [x1,y1,x2,y2,...]，两两切成段；已是 [[x1,y1,x2,y2],...] 则直接用
const toSegs = (line) => {
  if (!Array.isArray(line)) return [];
  if (Array.isArray(line[0])) return line.map((p) => [p[0], p[1], p[2], p[3]]);
  const pts = [];
  for (let i = 0; i + 1 < line.length; i += 2) pts.push([line[i], line[i + 1]]);
  const out = [];
  for (let i = 0; i + 1 < pts.length; i++) out.push([pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1]]);
  return out;
};
const idOf = (w) => w.primitiveId || w.id;
const netOf = (w) => w.net || '';

const target = {};
for (const w of wires) {
  const id = idOf(w);
  if (!ids.includes(id)) continue;
  const segs = toSegs(w.line);
  let bbox = null;
  const xs = [], ys = [];
  for (const s of segs) { xs.push(s[0], s[2]); ys.push(s[1], s[3]); }
  if (xs.length) bbox = { minX: Math.min(...xs), minY: Math.min(...ys), maxX: Math.max(...xs), maxY: Math.max(...ys) };
  target[id] = { id, net: netOf(w), segCount: segs.length, segs, bbox, attrs: [] };
}

// 所有属性里 parent 命中目标的都收
for (const a of attrs) {
  const p = a.parentPrimitiveId || '';
  if (target[p]) {
    target[p].attrs.push({ pid: a.primitiveId, key: a.key, value: a.value, x: a.x, y: a.y, rot: a.rotation });
  }
}

// 附带：所有 wire 上 key 含 Name 且 value 为电源/地名的属性分布，便于找「本应在哪根桩上」
const powerVal = {};
for (const a of attrs) {
  const k = a.key || '';
  const v = String(a.value || '');
  if (!/Name/i.test(k)) continue;
  if (!['GND', '+5V', 'VCC+5V', 'DP4', 'DM4', 'DP2', 'DM2', 'DP1', 'DM1', 'CC1', 'CC2'].includes(v)) continue;
  const p = a.parentPrimitiveId || '';
  (powerVal[v] = powerVal[v] || []).push({ pid: a.primitiveId, parent: p, x: a.x, y: a.y });
}

return { targets: target, powerVal };
