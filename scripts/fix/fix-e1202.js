/**
 * fix-e1202.js —— 修复「梳状短接」：把 e1202 的 15 段重启为基线的单段桩
 *
 * 故障：e1202 被拉成 x=115 竖线(y625→670) + 三个齿(y635/645/655)，
 *       在 CC2/DP/DM 三条引出线上各产生一个 junction，三网合一。
 * 修复：remove 旧线 → add [[115,645,145,645]] net='DP'（基线形态）
 * 铁律：不用 modify（合并段语义，P18）
 *
 * 用法: invoke --code-file scripts/fix/fix-e1202.js
 */
const PROJECT = '460ca6057dbd4eb98d4ab3bd9b4e5908';
const SCH = 'Schematic1';
const PAGE = 'P1';
const TARGET = 'e1202';
const BASE_LINE = [[115, 645, 145, 645]];
const BASE_NET = 'DP';

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const toSegs = (line) => {
  if (!Array.isArray(line)) return [];
  if (Array.isArray(line[0])) return line.map((p) => [p[0], p[1], p[2], p[3]]);
  const pts = [];
  for (let i = 0; i + 1 < line.length; i += 2) pts.push([line[i], line[i + 1]]);
  const out = [];
  for (let i = 0; i + 1 < pts.length; i++) out.push([pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1]]);
  return out;
};
const attrsOn = async (pid) => {
  const a = await eda.sch_PrimitiveAttribute.getAll();
  return a.filter((x) => x.parentPrimitiveId === pid).map((x) => ({ key: x.key, value: x.value, x: x.x, y: x.y, id: x.primitiveId }));
};

const out = { step: [] };

// ---- 0. 修前快照 ----
const before = (await eda.sch_PrimitiveWire.getAll()).find((w) => w.primitiveId === TARGET);
if (!before) throw new Error('TARGET_NOT_FOUND:' + TARGET);
out.before = { net: before.net, segs: toSegs(before.line), attrs: await attrsOn(TARGET) };
if (out.before.segs.length === 1 && out.before.segs[0].join(',') === BASE_LINE[0].join(',')) {
  out.step.push('ALREADY_BASE'); return out;
}

// ---- 1. 删除旧线（其上的多余 Name 属性随之消失）----
try {
  const r = await eda.sch_SourcePrimitiveWire.remove({ projectId: PROJECT, schematicName: SCH, pageName: PAGE, primitiveId: TARGET });
  out.remove = r === undefined ? 'undefined' : JSON.parse(JSON.stringify(r && r.ok !== undefined ? r : { v: r }));
} catch (e) { out.removeErr = String(e).slice(0, 300); }
await sleep(2000);
out.step.push('removed');
out.afterRemoveExists = !!(await eda.sch_PrimitiveWire.getAll()).find((w) => w.primitiveId === TARGET);

// ---- 2. 按基线重建单段 ----
try {
  const x = await eda.sch_SourcePrimitiveWire.add({
    projectId: PROJECT, schematicName: SCH, pageName: PAGE, line: BASE_LINE, net: BASE_NET,
  });
  out.add = x && x.value ? { primitiveId: x.value.primitiveId } : JSON.parse(JSON.stringify(x || {}));
  out.newId = x && x.value ? x.value.primitiveId : null;
} catch (e) { out.addErr = String(e).slice(0, 300); }
out.step.push('added');

// ---- 3. 等落盘 + 等画布重建 ----
try { out.persist = await eda.sch_SourceDocument.waitForPersistReady(); } catch (e) { out.persistErr = String(e).slice(0, 160); }
try { out.consistent = await eda.sch_Document.waitForAllDocsConsistent(); } catch (e) { out.consistErr = String(e).slice(0, 160); }
await sleep(2500);

// ---- 4. 回读确认 ----
const ws = await eda.sch_PrimitiveWire.getAll();
const nb = out.newId ? ws.find((w) => w.primitiveId === out.newId) : ws.find((w) => w.net === 'DP' && toSegs(w.line).length === 1 && toSegs(w.line)[0].join(',') === BASE_LINE[0].join(','));
out.after = nb ? { id: nb.primitiveId, net: nb.net, segs: toSegs(nb.line), attrs: await attrsOn(nb.primitiveId) } : null;
out.wireCount = ws.length;
// DP 网络上还有几根线、每根挂不挂 Name
out.dpWires = ws.filter((w) => w.net === 'DP').map((w) => ({ id: w.primitiveId, segCount: toSegs(w.line).length }));
return out;
