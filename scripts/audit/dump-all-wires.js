// 导出全部导线几何（id / net / 段数组），用于与基线做逐根 diff
const toSegs = (line) => {
  if (!Array.isArray(line)) return [];
  if (Array.isArray(line[0])) return line.map((p) => [p[0], p[1], p[2], p[3]]);
  const pts = [];
  for (let i = 0; i + 1 < line.length; i += 2) pts.push([line[i], line[i + 1]]);
  const out = [];
  for (let i = 0; i + 1 < pts.length; i++) out.push([pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1]]);
  return out;
};
const ws = await eda.sch_PrimitiveWire.getAll();
const rows = ws.map((w) => ({ id: w.primitiveId, net: w.net || '', segs: toSegs(w.line) }));
const attrs = await eda.sch_PrimitiveAttribute.getAll();
const nameAttrs = attrs.filter((a) => a.key === 'Name' && a.parentPrimitiveId).map((a) => ({ pid: a.primitiveId, value: a.value, x: a.x, y: a.y, parent: a.parentPrimitiveId }));
return { count: rows.length, rows, nameAttrs };
