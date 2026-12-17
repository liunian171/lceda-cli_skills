/**
 * add-wires.js —— 按段数组新增导线（带 net），逐根回读确认落地
 *
 * 用法: --code-file scripts/fix/add-wires.js \
 *         --args '{"wires":[{"line":[[825,595,825,585]],"net":"+5V"},{"line":[[930,585,930,575]],"net":"GND"}]}'
 * 可选 projectId / schematicName / pageName
 *
 * 行为：
 *   - 记录写前导线 id 集合；
 *   - 逐根 eda.sch_SourcePrimitiveWire.add({line, net})，等待后回读；
 *   - 新增的导线 = 写后 id 集合 − 写前 id 集合；按 net + 几何相等配对；
 *   - 同时回读新导线上的 Name 属性（key=Name, parent=新线 id）及其 valueVisible ——
 *     带 net 的 Wire.add 会自动生成 valueVisible=true 的竖排 Name（P52），
 *     本脚本只报告，不隐藏（隐藏由调用方另行 modify，以免一次脚本做两件事难以定位）。
 *   - 不调用 save()；持久化请随后单独跑 scripts/fix/save-doc.js（P54）。
 */
const args = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const PID = args.projectId || 'c963cd8148dc4a7d808dea894826967b';
const SCH = args.schematicName || 'Schematic1';
const PAGE = args.pageName || 'P1';
const WIRES = args.wires || [];
if (!WIRES.length) return { ok: false, err: 'NEED wires' };

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const toSegs = (line) => {
  if (!Array.isArray(line)) return [];
  if (line.length && Array.isArray(line[0])) return line.map((p) => [p[0], p[1], p[2], p[3]]);
  const out = [];
  for (let i = 0; i + 3 < line.length; i += 2) out.push([line[i], line[i + 1], line[i + 2], line[i + 3]]);
  return out;
};
const near = (a, b, tol = 0.01) => Math.abs(a - b) <= tol;
const eqSegs = (a, b) => a.length === b.length && a.every((s, i) => s.every((v, k) => near(v, b[i][k])));
const readWires = async () => ((await eda.sch_PrimitiveWire.getAll().catch(() => [])) || []).map((w) => ({
  id: (() => { try { return w.getState_PrimitiveId ? w.getState_PrimitiveId() : w.primitiveId; } catch (e) { return w.primitiveId; } })(),
  net: String((() => { try { return w.getState_Net ? w.getState_Net() : w.net; } catch (e) { return w.net; } })() || ''),
  segs: toSegs((() => { try { return w.getState_Line ? w.getState_Line() : w.line; } catch (e) { return w.line; } })()),
}));

await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);
const beforeWires = await readWires();
const beforeIds = new Set(beforeWires.map((w) => w.id));

const attempts = [];
for (let i = 0; i < WIRES.length; i++) {
  const req = WIRES[i];
  try {
    const ret = await eda.sch_SourcePrimitiveWire.add({ projectId: PID, schematicName: SCH, pageName: PAGE, line: req.line, net: req.net });
    attempts.push({ idx: i, net: req.net, ret: JSON.stringify(ret).slice(0, 240) });
  } catch (e) {
    attempts.push({ idx: i, net: req.net, err: String(e).slice(0, 240) });
  }
  await sleep(1200);
}
await sleep(1500);
await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);
const afterWires = await readWires();
const newWires = afterWires.filter((w) => !beforeIds.has(w.id));

const matched = [];
for (const req of WIRES) {
  const hit = newWires.find((w) => w.net === req.net && eqSegs(w.segs, req.line)) || null;
  matched.push({ reqNet: req.net, reqLine: req.line, found: !!hit, id: hit ? hit.id : null, net: hit ? hit.net : null, segs: hit ? hit.segs : null });
}

const newIds = new Set(newWires.map((w) => w.id));
const attrs = (await eda.sch_PrimitiveAttribute.getAll().catch(() => [])) || [];
const labelsOnNew = attrs
  .filter((a) => a.key === 'Name' && newIds.has(a.parentPrimitiveId))
  .map((a) => ({
    id: a.primitiveId, value: String(a.value || ''), x: a.x, y: a.y, parent: a.parentPrimitiveId,
    valueVisible: a.valueVisible,
    rotation: (() => { try { return a.getState_Rotation(); } catch (e) { return null; } })(),
    align: (() => { try { return a.getState_AlignMode(); } catch (e) { return null; } })(),
  }));

return {
  ok: matched.every((m) => m.found) && newWires.length === WIRES.length,
  wireCountBefore: beforeWires.length,
  wireCountAfter: afterWires.length,
  newWireCount: newWires.length,
  newWires,
  matched,
  labelsOnNew,
  attempts,
};
