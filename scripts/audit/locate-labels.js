/**
 * locate-labels.js —— 给定标签名，定位「哪些导线从标签上穿过/压住标签」
 *
 * 只读。回答：某根线到底连了谁、标签锚点是否落在线上（距离=0）。
 * 用法: invoke --code-file scripts/audit/locate-labels.js --args '{"labels":["CC2","DP","DM"]}'
 */
const args = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const labels = args.labels || [];

const toSegs = (line) => {
  if (!Array.isArray(line)) return [];
  if (Array.isArray(line[0])) return line.map((p) => [p[0], p[1], p[2], p[3]]);
  const out = [];
  for (let i = 0; i + 3 < line.length; i += 2) out.push([line[i], line[i + 1], line[i + 2] ?? line[i], line[i + 3] ?? line[i + 1]]);
  // 扁平数组格式为 [x1,y1,x2,y2,x3,y3...] —— 逐点连段
  const pts = [];
  for (let i = 0; i + 1 < line.length; i += 2) pts.push([line[i], line[i + 1]]);
  const seg2 = [];
  for (let i = 0; i + 1 < pts.length; i++) seg2.push([pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1]]);
  return seg2.length ? seg2 : out;
};

const distPS = (p, s) => {
  const [x1, y1, x2, y2] = s;
  const dx = x2 - x1, dy = y2 - y1, l2 = dx * dx + dy * dy;
  if (l2 === 0) return Math.hypot(p[0] - x1, p[1] - y1);
  let t = ((p[0] - x1) * dx + (p[1] - y1) * dy) / l2;
  t = Math.max(0, Math.min(1, t));
  return Math.hypot(p[0] - (x1 + t * dx), p[1] - (y1 + t * dy));
};

const ws = await eda.sch_PrimitiveWire.getAll();
const attrs = await eda.sch_PrimitiveAttribute.getAll();
const wires = ws.map((w) => {
  const segs = toSegs(w.line);
  const xs = segs.flatMap((s) => [s[0], s[2]]), ys = segs.flatMap((s) => [s[1], s[3]]);
  return { id: w.primitiveId, net: w.net, segs, segCount: segs.length,
           bbox: segs.length ? [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)] : null };
});

const labelRows = attrs.filter((a) => a.key === 'Global Net Name' && labels.includes(a.value) && a.valueVisible !== undefined)
  .map((a) => ({ id: a.primitiveId, text: a.value, x: a.x, y: a.y, rot: a.rotation, parent: a.parentPrimitiveId, valueVisible: a.valueVisible, keyVisible: a.keyVisible }));

// 每个标签：找出距离 0 的导线与 1.0 内的导线
const hit = labelRows.map((L) => {
  const near = wires.map((w) => {
    let best = 1e9, bestSeg = -1;
    w.segs.forEach((s, i) => { const d = distPS([L.x, L.y], s); if (d < best) { best = d; bestSeg = i; } });
    return { id: w.id, net: w.net, segCount: w.segCount, d: Math.round(best * 100) / 100, segIdx: bestSeg, seg: w.segs[bestSeg] };
  }).filter((n) => n.d <= (args.eps ?? 1.0)).sort((a, b) => a.d - b.d);
  return { label: L, onWire: near };
});

// 网络名 -> 导线 id 列表（同 net 归组，便于看「一根线管了哪些网」）
const byNet = {};
for (const w of wires) (byNet[w.net || '(empty)'] = byNet[w.net || '(empty)'] || []).push(w.id);

// 段数最多的前 6 根（新加的长线通常段数异常）
const topSeg = [...wires].sort((a, b) => b.segCount - a.segCount).slice(0, 6)
  .map((w) => ({ id: w.id, net: w.net, segCount: w.segCount, bbox: w.bbox, first: w.segs[0], last: w.segs[w.segs.length - 1] }));

return { wireCount: wires.length, labelCount: labelRows.length, hit, byNet, topSeg,
         netEmptyWires: wires.filter((w) => !w.net).map((w) => ({ id: w.id, segCount: w.segCount, bbox: w.bbox })) };
