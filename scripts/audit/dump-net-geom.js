/**
 * dump-net-geom.js —— 按网络名导出导线完整几何 + 匹配该名字的属性图元
 * 用法: invoke --code-file scripts/audit/dump-net-geom.js --args '{"nets":["CC2","DP","DM"]}'
 */
const args = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const nets = args.nets || [];

const toSegs = (line) => {
  if (!Array.isArray(line)) return [];
  if (Array.isArray(line[0])) return line.map((p) => [p[0], p[1], p[2], p[3]]);
  const pts = [];
  for (let i = 0; i + 1 < line.length; i += 2) pts.push([line[i], line[i + 1]]);
  const seg2 = [];
  for (let i = 0; i + 1 < pts.length; i++) seg2.push([pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1]]);
  return seg2;
};

const ws = await eda.sch_PrimitiveWire.getAll();
const wires = ws.filter((w) => nets.includes(w.net)).map((w) => ({
  id: w.primitiveId, net: w.net, segs: toSegs(w.line), raw: w.line,
}));

const attrs = await eda.sch_PrimitiveAttribute.getAll();
const attrHit = attrs.filter((a) => nets.includes(String(a.value))).map((a) => ({
  id: a.primitiveId, key: a.key, value: a.value, x: a.x, y: a.y, rot: a.rotation,
  parent: a.parentPrimitiveId, vv: a.valueVisible, kv: a.keyVisible, align: a.alignMode, fs: a.fontSize,
}));

return { wireCount: wires.length, wires, attrHit };
