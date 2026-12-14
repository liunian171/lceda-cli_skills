/**
 * move-netlabel.js —— 移动网络标签锚点，并回答两个问题：
 *   ① 网表还挂不挂（netMap 逐键 diff）
 *   ② 新锚点是否仍落在导线/引脚上（脱线 = 名字会变成孤立的）
 *
 * 接口：sch_SourcePrimitiveAttribute.updateNetLabel({projectId,schematicName,pageName,primitiveId,x,y,rotation?})
 * 用法：
 *   --args '{"id":"e1027","x":820,"y":372.5}'           绝对坐标
 *   --args '{"id":"e1027","dx":10}'                     相对位移
 *   --args '{"id":"e1027","x":810,"y":372.5,"dryRun":true}'  只算不写
 */
const args = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const PID = args.projectId || 'c963cd8148dc4a7d808dea894826967b';
const SCH = args.schematicName || 'Schematic1';
const PAGE = args.pageName || 'P1';
const ID = args.id;
if (!ID) return { ok: false, err: 'NEED id' };

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const netMapNow = async () => {
  const raw = await eda.sch_Netlist.getNetlist();
  const nl = typeof raw === 'string' && raw.length ? JSON.parse(raw) : { components: {} };
  const m = {};
  for (const k of Object.keys(nl.components || {})) {
    const c = nl.components[k];
    const des = (c.props && c.props.Designator) || k;
    for (const [pin, info] of Object.entries(c.pinInfoMap || {})) {
      const net = (info || {}).net;
      if (!net) continue;
      (m[net] = m[net] || []).push(des + '.' + String((info || {}).number ?? pin));
    }
  }
  for (const n of Object.keys(m)) m[n].sort();
  return m;
};

const diffMap = (a, b) => {
  const out = [];
  for (const k of new Set([...Object.keys(a), ...Object.keys(b)])) {
    const x = (a[k] || []).join(','), y = (b[k] || []).join(',');
    if (x !== y) out.push({ net: k, before: a[k] || [], after: b[k] || [] });
  }
  return out;
};

// 锚点是否落在导线段 / 引脚坐标上（EDA 要求网络标签吸附在图元上，脱线即断网）
const toSegs = (line) => {
  if (!Array.isArray(line)) return [];
  if (Array.isArray(line[0])) return line.map((p) => [p[0], p[1], p[2], p[3]]);
  const pts = [];
  for (let i = 0; i + 1 < line.length; i += 2) pts.push([line[i], line[i + 1]]);
  const out = [];
  for (let i = 0; i + 1 < pts.length; i++) out.push([pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1]]);
  return out;
};
const near = (v, t) => Math.abs(v - t) < 0.01;
const onSeg = (px, py, s) => {
  const [x1, y1, x2, y2] = s;
  if (near(x1, x2)) return near(px, x1) && py >= Math.min(y1, y2) - 0.01 && py <= Math.max(y1, y2) + 0.01;
  if (near(y1, y2)) return near(py, y1) && px >= Math.min(x1, x2) - 0.01 && px <= Math.max(x1, x2) + 0.01;
  // 斜段：叉积判共线 + 夹逼
  const cross = (x2 - x1) * (py - y1) - (y2 - y1) * (px - x1);
  if (Math.abs(cross) > 0.05) return false;
  return px >= Math.min(x1, x2) - 0.01 && px <= Math.max(x1, x2) + 0.01;
};

const wires = await eda.sch_PrimitiveWire.getAll();
const segsOf = (id) => {
  const w = wires.find((x) => x.primitiveId === id);
  if (!w) return [];
  return toSegs(w.line).map((s) => ({ seg: s, id: w.primitiveId, net: w.net || '' }));
};

const getLabel = async (id) => {
  const arr = await eda.sch_PrimitiveAttribute.getAll();
  const a = arr.find((x) => x.primitiveId === id);
  if (!a) return null;
  return {
    id, key: a.key, value: a.value, x: a.x, y: a.y,
    align: (() => { try { return a.getState_AlignMode(); } catch (e) { return null; } })(),
    rotation: (() => { try { return a.getState_Rotation(); } catch (e) { return null; } })(),
    parent: a.parentPrimitiveId || null,
    valueVisible: a.valueVisible,
  };
};

const locates = (px, py) => {
  const hits = [];
  for (const w of wires) {
    for (const s of toSegs(w.line)) if (onSeg(px, py, s)) hits.push({ kind: 'wire', id: w.primitiveId, net: w.net || '', seg: s });
  }
  return hits;
};

const before = await getLabel(ID);
if (!before) return { ok: false, stage: 'find-label', id: ID };
const nx = args.x !== undefined ? args.x : before.x + (args.dx || 0);
const ny = args.y !== undefined ? args.y : before.y + (args.dy || 0);
const wantRot = args.rotation !== undefined ? args.rotation : before.rotation;

const plan = { from: { x: before.x, y: before.y, rotation: before.rotation }, to: { x: nx, y: ny, rotation: wantRot }, onWireBefore: locates(before.x, before.y), onWireAfter: locates(nx, ny) };
if (args.dryRun) return { ok: true, dryRun: true, label: before, ...plan };

const nmBefore = await netMapNow();
let ret = null, err = null;
try {
  const opt = {
    projectId: PID, schematicName: SCH, pageName: PAGE,
    primitiveId: ID, x: nx, y: ny,
  };
  if (args.rotation !== undefined) opt.rotation = args.rotation;
  ret = await eda.sch_SourcePrimitiveAttribute.updateNetLabel(opt);
} catch (e) { err = String(e).slice(0, 300); }
await sleep(2500);
try { await eda.sch_Document.waitForAllDocsConsistent(); } catch (e) {}

const after = await getLabel(ID);
const nmAfter = await netMapNow();
const nmDiff = diffMap(nmBefore, nmAfter);
const afterWires = await eda.sch_PrimitiveWire.getAll();
const parentWire = afterWires.find((w) => w.primitiveId === (after && after.parent));

return {
  ok: !err && !!after && near(after.x, nx) && near(after.y, ny)
      && (args.rotation === undefined || after.rotation === args.rotation),
  err,
  ret: ret && typeof ret === 'object' ? JSON.parse(JSON.stringify(ret)).slice?.(0) : String(ret).slice(0, 200),
  label: after, plan,
  parentWire: parentWire ? { id: parentWire.primitiveId, net: parentWire.net || '', segs: toSegs(parentWire.line) } : null,
  netDiff: nmDiff,
  netCount: Object.keys(nmAfter).length,
  connCount: Object.values(nmAfter).reduce((s, x) => s + x.length, 0),
  verdict: err ? 'ERROR' : (!after ? 'LOST_LABEL' : (nmDiff.length === 0 ? 'NET_UNCHANGED' : 'NET_CHANGED')),
};
