/**
 * snapshot.js —— 改动前的「四件套」基线快照（只读，3 秒内完成）
 *
 * 为什么不是只记标签坐标：
 *   坐标是 L3（视觉），实测本次故障三个 Name 属性的 x/y 一个都没变，
 *   变的是 parentPrimitiveId（三个名字被挪到同一根线上）→ 只有 parent 能指认。
 *
 * 四件套：
 *   L1 身份：导线 id 集合 + 标签 id 集合 + 标签 parentPrimitiveId
 *   L2 电气：netMap（net → [位号.引脚]）★ 唯一硬证据
 *   L3 视觉：标签锚点坐标、导线几何
 *   L4 形式：DRC 结果（严格模式）
 *
 * 用法: --code-file scripts/audit/snapshot.js --args '{"tag":"before-fix"}'
 * 落盘: design/snapshots/<tag>-<ts>.json  （用 save-snapshot.py）
 * 指定页（可选）：--args '{"tag":"before-fix","pageUuid":"1ea7c759aced6d86","projectId":"50890104b60a4ad58b9ec7504028c606"}'
 *   → 快照前显式打开并激活该页（P1：活工程默认激活页可能不是目标页，直接采会采到别的页）
 */
const args = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let pageInfo = null;
if (args.pageUuid && args.projectId) {
  const TAB = String(args.pageUuid) + '@' + String(args.projectId);
  await eda.dmt_EditorControl.openDocument(String(args.pageUuid)).catch(() => null);
  await eda.dmt_EditorControl.waitForDocumentReady(TAB, 20000).catch(() => null);
  await eda.dmt_EditorControl.activateDocument(TAB).catch(() => null);
  await sleep(1200);
  const cur = await eda.dmt_Schematic.getCurrentSchematicPageInfo().catch(() => null);
  pageInfo = cur ? { uuid: cur.uuid, name: cur.name } : null;
  if (!cur || cur.uuid !== String(args.pageUuid)) {
    throw new Error('NOT_ACTIVE_PAGE ' + JSON.stringify(pageInfo));
  }
}

const toSegs = (line) => {
  if (!Array.isArray(line)) return [];
  if (Array.isArray(line[0])) return line.map((p) => [p[0], p[1], p[2], p[3]]);
  const pts = [];
  for (let i = 0; i + 1 < line.length; i += 2) pts.push([line[i], line[i + 1]]);
  const out = [];
  for (let i = 0; i + 1 < pts.length; i++) out.push([pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1]]);
  return out;
};

// ---- L2 电气：netMap ----
const nl = JSON.parse(await eda.sch_Netlist.getNetlist());
const netMap = {};
for (const k of Object.keys(nl.components || {})) {
  const c = nl.components[k];
  const des = (c.props && c.props.Designator) || k;
  const pins = c.pinInfoMap || {};
  for (const p of Object.keys(pins)) {
    const info = pins[p] || {};
    if (!info.net) continue;
    (netMap[info.net] = netMap[info.net] || []).push(des + '.' + (info.number ?? p));
  }
}
for (const n of Object.keys(netMap)) netMap[n].sort();

// ---- L1 + L3：导线 ----
const ws = await eda.sch_PrimitiveWire.getAll();
const wires = ws.map((w) => {
  const s = toSegs(w.line);
  return { id: w.primitiveId, net: w.net || '', segs: s };
});

// ---- L1 + L3：标签（Name / Global Net Name）★ parent 是关键 ----
const attrs = await eda.sch_PrimitiveAttribute.getAll();
const labels = attrs
  .filter((a) => (a.key === 'Name' || a.key === 'Global Net Name') && a.value && a.valueVisible !== false)
  .map((a) => ({
    id: a.primitiveId, key: a.key, text: String(a.value),
    x: a.x, y: a.y, parent: a.parentPrimitiveId || null,
  }));

// ---- L1：器件位号 ----
const comps = (await eda.sch_PrimitiveComponent.getAll()).map((c) => ({
  id: c.primitiveId,
  des: (() => { try { return c.getState_Designator(); } catch (e) { return null; } })(),
}));

// ---- L4：DRC ----
let drc = { total: null, byType: {} };
try {
  const r = await eda.sch_Drc.check(true, false, true);
  if (Array.isArray(r)) {
    drc.total = r.length;
    for (const e of r) drc.byType[e.type] = (drc.byType[e.type] || 0) + 1;
  }
} catch (e) { drc.err = String(e).slice(0, 120); }

return {
  tag: args.tag || null,
  ts: Date.now(),
  page: pageInfo,
  doc: { wireCount: wires.length, segCount: wires.reduce((s, w) => s + w.segs.length, 0),
         componentCount: comps.length, labelCount: labels.length,
         netCount: Object.keys(netMap).length,
         connCount: Object.values(netMap).reduce((s, x) => s + x.length, 0) },
  netMap, wires, labels, comps, drc,
};
